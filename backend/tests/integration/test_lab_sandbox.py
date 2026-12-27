"""Runs real containers. Where there is no Docker, the tests are skipped, but never in CI."""

import json
import os
import subprocess
import time
from pathlib import Path

import pytest

from sentinel.lab.sandbox import Ending, Limits, Run, Sandbox, SandboxError

IMAGE = "python:3.13-slim-trixie"


def docker(*arguments: str) -> str:
    done = subprocess.run(  # noqa: S603
        ["docker", *arguments],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
        timeout=300,
    )
    return done.stdout


@pytest.fixture(scope="module")
def sandbox() -> Sandbox:
    try:
        if not docker("images", "--quiet", IMAGE):
            docker("pull", "--quiet", IMAGE)
    except (OSError, subprocess.SubprocessError):
        if os.environ.get("CI"):
            raise
        pytest.skip("Docker is not running")
    return Sandbox(IMAGE)


def containers() -> list[str]:
    return docker("ps", "--all", "--quiet", "--filter", "name=sentinel-lab-").split()


def ended(run: Run) -> tuple[Ending, str]:
    return run.ending, run.errors


@pytest.mark.case("L1-01.4")
def test_a_program_reads_its_files_and_answers(sandbox: Sandbox) -> None:
    run = sandbox.run("print(open('numbers.csv').read().upper())", {"numbers.csv": b"a,b"})
    assert (run.ending, run.exit_code, run.output, run.errors) == (Ending.FINISHED, 0, "A,B\n", "")
    assert run.image.startswith("sha256:")
    failed = sandbox.run("print('before'); raise ValueError('no')")
    assert (failed.ending, failed.exit_code, failed.output) == (Ending.FAILED, 1, "before\n")
    assert "ValueError: no" in failed.errors


@pytest.mark.case("L1-01.1")
def test_there_is_no_network(sandbox: Sandbox) -> None:
    program = """
import socket
for target in (("1.1.1.1", 53), ("172.17.0.1", 22), ("169.254.169.254", 80)):
    try:
        socket.create_connection(target, timeout=3)
    except OSError as error:
        print(error.strerror)
    else:
        print("connected")
try:
    socket.getaddrinfo("example.org", 443)
except socket.gaierror:
    print("no names")
print([name for _, name in socket.if_nameindex()])
"""
    run = sandbox.run(program)
    lines = run.output.splitlines()
    assert lines[:4] == ["Network is unreachable"] * 3 + ["no names"], ended(run)
    assert "eth0" not in lines[4]


@pytest.mark.case("L1-01.2")
def test_nothing_of_the_host_is_visible(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("SENTINEL_SECRET", "hunter2")
    # Docker's client would hand these settings to every container.
    proxies = {"proxies": {"default": {"httpProxy": "http://user:hunter2@proxy.test"}}}
    (tmp_path / "config.json").write_text(json.dumps(proxies))
    monkeypatch.setenv("DOCKER_CONFIG", str(tmp_path))
    program = f"""
import glob, os
print("hunter2" in str(dict(os.environ)))
print(os.path.exists({str(Path(__file__))!r}), os.path.exists({str(Path.home() / ".ssh")!r}))
print(os.path.exists("/var/run/docker.sock"))
print(os.getuid(), os.listdir("."))
print([name for name in glob.glob("/proc/[0-9]*/cmdline") if b"python" not in open(name, "rb").read()][1:])
status = open("/proc/self/status").read()
print("CapEff:\\t0000000000000000" in status, "NoNewPrivs:\\t1" in status)
"""
    run = sandbox.run(program)
    assert run.output.splitlines() == [
        "False",
        "False False",
        "False",
        "65534 ['main.py']",
        "[]",
        "True True",
    ], ended(run)


@pytest.mark.case("L1-01.2")
def test_a_program_writes_only_to_its_own_scratch_space(sandbox: Sandbox) -> None:
    program = """
import errno, os
for path in ("/work/main.py", "/work/new", "/usr/new", "/etc/passwd"):
    try:
        open(path, "a")
    except OSError as error:
        print(errno.errorcode[error.errno])
try:
    with open("/tmp/big", "wb") as file:
        for _ in range(20):
            file.write(bytes(1024 * 1024))
except OSError as error:
    print(errno.errorcode[error.errno])
"""
    run = sandbox.run(program, limits=Limits(disk_mb=8))
    assert run.output.splitlines()[-1] == "ENOSPC", ended(run)
    assert set(run.output.splitlines()[:-1]) <= {"EROFS", "EACCES"}
    assert len(run.output.splitlines()) == 5
    assert sandbox.run("import os; print(os.listdir('/tmp'))").output == "[]\n"


@pytest.mark.case("L1-01.3")
def test_a_program_that_breaks_a_limit_is_stopped(sandbox: Sandbox) -> None:
    started = time.monotonic()
    endless = sandbox.run(
        """
import signal
signal.signal(signal.SIGTERM, signal.SIG_IGN)
print("on", flush=True)
while True: pass
""",
        limits=Limits(seconds=2),
    )
    assert (endless.ending, endless.exit_code, endless.output) == (Ending.TIMED_OUT, None, "on\n")
    assert time.monotonic() - started < 15

    greedy = sandbox.run("data = bytearray(400 * 1024 * 1024)", limits=Limits(memory_mb=64))
    assert greedy.ending is Ending.OUT_OF_MEMORY

    noisy = sandbox.run("while True: print('x' * 1000)", limits=Limits(output_kb=100))
    assert (noisy.ending, len(noisy.output)) == (Ending.TOO_MUCH_OUTPUT, 100 * 1024)
    assert containers() == []


@pytest.mark.case("L1-01.3")
def test_a_program_cannot_start_more_processes_than_allowed(sandbox: Sandbox) -> None:
    program = """
import os, sys, time
for started in range(100):
    try:
        if os.fork() == 0:
            time.sleep(30)
            os._exit(0)
    except BlockingIOError:
        print(started)
        sys.exit(3)
"""
    run = sandbox.run(program, limits=Limits(processes=10))
    assert (run.ending, run.exit_code) == (Ending.FAILED, 3), ended(run)
    assert int(run.output) < 10
    # The processes that were still asleep are gone with the container.
    assert run.seconds < 15
    assert containers() == []


@pytest.mark.case("L1-01.4")
def test_a_broken_sandbox_is_no_result(sandbox: Sandbox) -> None:
    with pytest.raises(SandboxError, match="No such image"):
        Sandbox("sentinel-no-such-image")
    with pytest.raises(SandboxError, match="runtime"):
        Sandbox(IMAGE, runtime="no-such-runtime").run("print(1)")
    with pytest.raises(ValueError, match="plain file name"):
        sandbox.run("print(1)", {"../escape": b""})
    assert containers() == []
