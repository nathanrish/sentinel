import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).parents[3] / "scripts"))
from check_traceability import check

STORY = """### S1-01 A story
**Status:** {status}

| Case | Level | Given, when, then |
| --- | --- | --- |
| S1-01.1 | unit | ... |
| S1-01.2 | ci | ... |
| S1-01.3 | manual | ... |
"""


@pytest.fixture
def root(tmp_path: Path) -> Path:
    for folder in ("docs/stories", "backend/tests", "frontend/src", "frontend/e2e", ".github/workflows"):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "docs/stories/m0.md").write_text(STORY.format(status="Done"))
    (tmp_path / "backend/tests/test_a.py").write_text('@pytest.mark.case("S1-01.1")')
    (tmp_path / ".github/workflows/ci.yml").write_text("- name: Lint [S1-01.2]")
    return tmp_path


@pytest.mark.case("S0-06.4")
def test_covered_story_passes(root: Path) -> None:
    assert check(root) == []


@pytest.mark.case("S0-06.4")
def test_untested_case_of_a_done_story_is_named(root: Path) -> None:
    (root / "backend/tests/test_a.py").write_text("")
    assert check(root) == ["S1-01.1: its story is Done but nothing covers it"]
    (root / "docs/stories/m0.md").write_text(STORY.format(status="Planned"))
    assert check(root) == []


@pytest.mark.case("S0-06.4")
def test_test_for_an_unknown_case_is_named(root: Path) -> None:
    (root / "frontend/src/a.test.tsx").write_text('it("[S9-99.9] does something")')
    assert check(root) == ["S9-99.9: named by a test but not in any story"]
