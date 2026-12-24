"""Check that stories and tests agree. Run from anywhere; exits with 1 if they do not.

A story marked Done needs a test for each unit, contract, integration, ui and e2e case, and a named CI step
for each ci case. Manual cases are exempt. Tests and CI steps may only name cases that exist.
"""

import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).parents[1]
STATUSES = {"Planned", "In progress", "Done"}
LEVELS = {"unit", "contract", "integration", "ui", "e2e", "ci", "manual"}

_CASE_ID = r"[A-Z]\d-\d{2}\.\d+"
_STORY = re.compile(r"^### ([A-Z]\d-\d{2}) ", re.MULTILINE)
_STATUS = re.compile(r"^\*\*Status:\*\* ([^.\n]+)", re.MULTILINE)
_CASE_ROW = re.compile(rf"^\| ({_CASE_ID}) \| (\S+) \|", re.MULTILINE)
_PYTHON_MARK = re.compile(r"mark\.case\(([^)]*)\)")
_BRACKETED = re.compile(rf"\[((?:{_CASE_ID})(?:, {_CASE_ID})*)\]")


@dataclass(frozen=True)
class Case:
    id: str
    level: str
    done: bool


def read_cases(stories: Path) -> tuple[dict[str, Case], list[str]]:
    cases: dict[str, Case] = {}
    problems: list[str] = []
    for file in sorted(stories.glob("m*.md")):
        parts = _STORY.split(file.read_text(encoding="utf-8"))
        for story, body in zip(parts[1::2], parts[2::2], strict=True):
            status = _STATUS.search(body)
            if not status or status[1] not in STATUSES:
                problems.append(f"{story}: the status must be one of {', '.join(sorted(STATUSES))}")
                continue
            for case_id, level in _CASE_ROW.findall(body):
                if level not in LEVELS:
                    problems.append(f"{case_id}: unknown level {level}")
                if case_id in cases or not case_id.startswith(f"{story}."):
                    problems.append(f"{case_id}: repeated, or under the wrong story")
                cases[case_id] = Case(case_id, level, status[1] == "Done")
    return cases, problems


def _bracketed_ids(files: list[Path]) -> set[str]:
    text = "\n".join(file.read_text(encoding="utf-8") for file in files)
    return {case_id for group in _BRACKETED.findall(text) for case_id in group.split(", ")}


def check(root: Path) -> list[str]:
    cases, problems = read_cases(root / "docs/stories")
    python = "\n".join(
        file.read_text(encoding="utf-8") for file in (root / "backend/tests").rglob("test_*.py")
    )
    tested = {
        case_id for arguments in _PYTHON_MARK.findall(python) for case_id in re.findall(_CASE_ID, arguments)
    }
    tested |= _bracketed_ids(
        [*(root / "frontend/src").rglob("*.test.tsx"), *(root / "frontend/e2e").glob("*.spec.ts")]
    )
    in_ci = _bracketed_ids(list((root / ".github/workflows").glob("*.yml")))

    problems += [
        f"{case_id}: named by a test but not in any story" for case_id in (tested | in_ci) - set(cases)
    ]
    for case in cases.values():
        covered = in_ci if case.level == "ci" else tested
        if case.done and case.level != "manual" and case.id not in covered:
            problems.append(f"{case.id}: its story is Done but nothing covers it")
    return sorted(problems)


if __name__ == "__main__":
    found = check(ROOT)
    print("\n".join(found) or "Stories and tests agree.")
    sys.exit(bool(found))
