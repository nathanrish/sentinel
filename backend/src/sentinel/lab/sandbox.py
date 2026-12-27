"""Runs untrusted Python in a container without network, secrets or host files (ADR-039)."""

import os
import shutil
import subprocess
import tempfile
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import IO

# The user and group `nobody`.
# What Docker says about a program that ended by SIGKILL.
_KILLED = "137"
_NOBODY = "65534:65534"
_PROGRAM = "main.py"
_FILES = "/work"
_POLL_SECONDS = 0.05
_COMMAND_SECONDS = 60
_READABLE_DIRECTORY = 0o755
_READABLE_FILE = 0o644
# Docker's client hands the proxy settings of its user to every container. They can hold a password.
_PROXY_SETTINGS = ("HTTP_PROXY", "HTTPS_PROXY", "FTP_PROXY", "ALL_PROXY", "NO_PROXY")


class Ending(StrEnum):
    FINISHED = "finished"
    # The program ended with an error of its own, also if it was refused a process, a file or a connection.
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    OUT_OF_MEMORY = "out_of_memory"
    TOO_MUCH_OUTPUT = "too_much_output"


@dataclass(frozen=True, slots=True)
class Limits:
    seconds: float = 60
    memory_mb: int = 512
    processes: int = 64
    cpus: float = 1
    # What the program may write to /tmp. It cannot write anywhere else.
    disk_mb: int = 64
    output_kb: int = 1024


@dataclass(frozen=True, slots=True)
class Run:
    """The record of one run."""

    ending: Ending
    exit_code: int | None
    seconds: float
    output: str
    errors: str
    # The exact image, so that the run can be repeated.
    image: str
    limits: Limits


class SandboxError(Exception):
    """The sandbox itself does not work. It says nothing about the program."""


class Sandbox:
    def __init__(self, image: str, runtime: str | None = None) -> None:
        """Take an image that is there. `runtime` can name a stronger one, such as gVisor's `runsc`."""
        self._image = _docker("image", "inspect", "--format", "{{.Id}}", image)
        self._runtime = runtime

    def run(
        self, program: str, files: Mapping[str, bytes] | None = None, limits: Limits | None = None
    ) -> Run:
        """Run a Python program. It finds the files, which it cannot change, in its working directory."""
        limits = limits or Limits()
        name = f"sentinel-lab-{uuid.uuid4().hex}"
        with tempfile.TemporaryDirectory(prefix="sentinel-lab-") as directory:
            _write(Path(directory), {**(files or {}), _PROGRAM: program.encode()})
            try:
                _docker("create", "--name", name, *self._options(Path(directory), limits))
                return self._run(name, limits)
            finally:
                _call("rm", "--force", "--volumes", name)

    def _options(self, directory: Path, limits: Limits) -> list[str]:
        memory = f"{limits.memory_mb}m"
        proxies = [f"--env={name}=" for setting in _PROXY_SETTINGS for name in (setting, setting.lower())]
        return [
            *([f"--runtime={self._runtime}"] if self._runtime else []),
            *proxies,
            "--pull=never",
            "--network=none",
            "--hostname=sandbox",
            f"--user={_NOBODY}",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--read-only",
            f"--tmpfs=/tmp:rw,noexec,nosuid,nodev,size={limits.disk_mb}m",
            f"--mount=type=bind,source={directory},target={_FILES},readonly",
            f"--workdir={_FILES}",
            f"--memory={memory}",
            # The same as the memory, so that there is no swap on top.
            f"--memory-swap={memory}",
            f"--pids-limit={limits.processes}",
            f"--cpus={limits.cpus}",
            "--ulimit=core=0",
            "--log-driver=none",
            "--init",
            "--entrypoint=python",
            self._image,
            "-B",
            _PROGRAM,
        ]

    def _run(self, name: str, limits: Limits) -> Run:
        with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
            started = time.monotonic()
            with subprocess.Popen(  # noqa: S603 - the arguments are ours
                [_client(), "start", "--attach", name], stdin=subprocess.DEVNULL, stdout=output, stderr=errors
            ) as process:
                stopped = _watch(process, (output, errors), started, limits)
                if stopped:
                    # It may have ended in the meantime, so an error here says nothing.
                    _call("kill", name)
                process.wait(_COMMAND_SECONDS)
            seconds = time.monotonic() - started
            exit_code, out_of_memory, problem = _docker(
                "inspect", "--format", "{{.State.ExitCode}}|{{.State.OOMKilled}}|{{.State.Error}}", name
            ).split("|", 2)
            if problem:
                raise SandboxError(problem)
            # Docker can miss that the kernel ended a program for its memory. Nobody else kills one.
            if stopped is None and (out_of_memory == "true" or exit_code == _KILLED):
                stopped = Ending.OUT_OF_MEMORY
            return Run(
                ending=stopped or (Ending.FINISHED if exit_code == "0" else Ending.FAILED),
                exit_code=None if stopped else int(exit_code),
                seconds=round(seconds, 3),
                output=_read(output, limits),
                errors=_read(errors, limits),
                image=self._image,
                limits=limits,
            )


def _watch(
    process: subprocess.Popen[bytes], streams: tuple[IO[bytes], IO[bytes]], started: float, limits: Limits
) -> Ending | None:
    """Wait for the end of the program. The limit that it broke, or None if it ended by itself."""
    while True:
        try:
            process.wait(_POLL_SECONDS)
        except subprocess.TimeoutExpired:
            ended = False
        else:
            ended = True
        if any(os.fstat(stream.fileno()).st_size > limits.output_kb * 1024 for stream in streams):
            return Ending.TOO_MUCH_OUTPUT
        if ended:
            return None
        if time.monotonic() - started > limits.seconds:
            return Ending.TIMED_OUT


def _read(stream: IO[bytes], limits: Limits) -> str:
    """The start of the text. PostgreSQL stores no zero characters."""
    stream.seek(0)
    return stream.read(limits.output_kb * 1024).decode(errors="replace").replace("\0", "\ufffd")


def _write(directory: Path, files: Mapping[str, bytes]) -> None:
    for name, content in files.items():
        if PurePosixPath(name).name != name:
            raise ValueError(f"{name} is not a plain file name")
        path = directory / name
        path.write_bytes(content)
        path.chmod(_READABLE_FILE)
    # The user in the container is not the one who made the directory.
    directory.chmod(_READABLE_DIRECTORY)


def _docker(*arguments: str) -> str:
    done = _call(*arguments)
    if done.returncode:
        raise SandboxError(done.stderr.strip())
    return done.stdout.strip()


def _call(*arguments: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(  # noqa: S603 - the arguments are ours
            [_client(), *arguments], capture_output=True, text=True, timeout=_COMMAND_SECONDS, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise SandboxError(f"Docker does not answer: {error}") from error


def _client() -> str:
    path = shutil.which("docker")
    if path is None:
        raise SandboxError("Docker is not installed.")
    return path
