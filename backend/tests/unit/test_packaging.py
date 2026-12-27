import tomllib
from pathlib import Path

PROJECT = Path(__file__).parents[2] / "pyproject.toml"


def test_hosted_api_is_installed_without_the_research_packages() -> None:
    """Vercel installs every default group but `dev`. The research packages make the API too large to start there."""
    settings = tomllib.loads(PROJECT.read_text(encoding="utf-8"))
    assert settings["tool"]["uv"]["default-groups"] == ["dev"]
    assert {"include-group": "research"} in settings["dependency-groups"]["dev"]
