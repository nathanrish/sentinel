"""A stand-in for the ATT&CK file host, built from an excerpt of release 20.2."""

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from sentinel.ingestion.adapters.attack import INDEX_URL, release_url
from sentinel.ingestion.domain import NotFoundError

VERSION = "20.2"
EXCERPT = Path(__file__).parent / "contract/fixtures/attack-enterprise-20.2-excerpt.json"

type Item = dict[str, Any]


def excerpt() -> dict[str, Item]:
    return {item["id"]: item for item in json.loads(EXCERPT.read_bytes())["objects"]}


def bundle(items: Iterable[Item], version: str = VERSION) -> bytes:
    """A release that lists exactly these objects."""
    others = [item for item in items if item["type"] != "x-mitre-collection"]
    collection = next(item for item in excerpt().values() if item["type"] == "x-mitre-collection") | {
        "x_mitre_version": version,
        "x_mitre_contents": [{"object_ref": item["id"]} for item in others],
    }
    return json.dumps({"type": "bundle", "objects": [collection, *others]}).encode()


def find(items: dict[str, Item], kind: str, name: str) -> Item:
    return next(item for item in items.values() if item["type"] == kind and item.get("name") == name)


def index(*versions: str) -> bytes:
    collections = [
        {"name": "ICS ATT&CK", "versions": [{"version": "99.0"}]},
        {"name": "Enterprise ATT&CK", "versions": [{"version": version} for version in versions]},
    ]
    return json.dumps({"collections": collections}).encode()


class AttackFiles:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.requested: list[str] = []

    def publish(self, version: str = VERSION, items: Iterable[Item] | None = None) -> None:
        self.files[release_url(version)] = bundle(excerpt().values() if items is None else items, version)
        self.files[INDEX_URL] = index(version)

    def fetch(self, url: str) -> bytes:
        self.requested.append(url)
        if url not in self.files:
            raise NotFoundError("The source answered HTTP 404.", 404)
        return self.files[url]
