"""Check that every installed Python package and locked npm package has an approved open-source licence.

Run with the backend's environment: cd backend && uv run python ../scripts/check_licences.py
"""

import json
import re
import sys
from importlib.metadata import distributions
from pathlib import Path

LOCKFILE = Path(__file__).parents[1] / "frontend/package-lock.json"
APPROVED = {
    "0BSD", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "BlueOak-1.0.0", "CC-BY-4.0", "CC0-1.0", "ISC",
    "LGPL-3.0-only", "MIT", "MIT-0", "MPL-2.0", "OFL-1.1", "PSF-2.0", "Python-2.0", "Unlicense", "Zlib",
}  # fmt: skip
CLASSIFIERS = {
    "Apache Software License": "Apache-2.0",
    "BSD License": "BSD-3-Clause",
    "ISC License (ISCL)": "ISC",
    "MIT License": "MIT",
    "Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
}
# Packages whose metadata does not name a licence. Each was read by hand.
CHECKED_BY_HAND: dict[str, str] = {}


def is_approved(expression: str) -> bool:
    """Accept an SPDX expression if every AND part has an approved OR choice."""
    parts = re.sub(r"[()]", "", expression).split(" AND ")
    return all(any(choice.strip() in APPROVED for choice in part.split(" OR ")) for part in parts)


def python_licences() -> dict[str, str]:
    licences = {}
    for package in distributions():
        metadata, name = package.metadata, package.metadata["Name"]
        classifiers = [
            CLASSIFIERS.get(value.rsplit(" :: ", 1)[-1], value)
            for value in metadata.get_all("Classifier", [])
            if value.startswith("License ::")
        ]
        stated = metadata.get("License-Expression") or " AND ".join(classifiers) or metadata.get("License")
        licences[name] = CHECKED_BY_HAND.get(name) or stated or "not stated"
    return licences


def npm_licences() -> dict[str, str]:
    packages = json.loads(LOCKFILE.read_text(encoding="utf-8"))["packages"]
    return {
        name.rsplit("node_modules/", 1)[-1]: package.get("license", "not stated")
        for name, package in packages.items()
        if name
    }


if __name__ == "__main__":
    licences = python_licences() | npm_licences()
    refused = {name: licence for name, licence in licences.items() if not is_approved(licence)}
    for name, licence in sorted(refused.items()):
        print(f"{name}: {licence[:80]!r} is not an approved licence")
    print(f"Checked {len(licences)} packages, {len(refused)} refused.")
    sys.exit(bool(refused))
