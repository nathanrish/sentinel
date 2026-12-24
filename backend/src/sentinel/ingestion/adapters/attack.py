"""Reads releases of MITRE ATT&CK for Enterprise, published as STIX 2.1 bundles.

Format: https://github.com/mitre-attack/attack-stix-data/blob/master/USAGE.md
"""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sentinel.ingestion.domain import MalformedPayloadError, PartialPayloadError, RejectedRecord
from sentinel.intelligence.domain import (
    ATTACK_SOURCE_ID,
    AttackKind,
    AttackObject,
    AttackReference,
    AttackRelationship,
    AttackRelationshipType,
)

SOURCE_ID = ATTACK_SOURCE_ID
SOURCE_NAME = "MITRE ATT&CK for Enterprise"
HOMEPAGE_URL = "https://attack.mitre.org"
LICENCE = "ATT&CK Terms of Use"

_FILES_URL = "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master"
INDEX_URL = f"{_FILES_URL}/index.json"
_COLLECTION = "Enterprise ATT&CK"
_VERSION = re.compile(r"\d+\.\d+")

_KINDS = {
    "x-mitre-tactic": AttackKind.TACTIC,
    "attack-pattern": AttackKind.TECHNIQUE,
    "intrusion-set": AttackKind.GROUP,
    "malware": AttackKind.SOFTWARE,
    "tool": AttackKind.SOFTWARE,
    "campaign": AttackKind.CAMPAIGN,
    "course-of-action": AttackKind.MITIGATION,
}
_PARENT, _REPLACEMENT = "subtechnique-of", "revoked-by"
# Detection guidance is not collected.
_NOT_COLLECTED = {"detects"}
_SITE = "mitre-attack"


def release_url(version: str) -> str:
    return f"{_FILES_URL}/enterprise-attack/enterprise-attack-{version}.json"


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


@dataclass(frozen=True, slots=True)
class Release:
    version: str
    released_at: datetime
    copyright: str
    objects: tuple[AttackObject, ...]
    relationships: tuple[AttackRelationship, ...]
    rejected: tuple[RejectedRecord, ...]


def newest_version(content: bytes) -> str:
    """The newest release that MITRE's index lists."""
    try:
        collections = json.loads(content)["collections"]
        versions = next(item["versions"] for item in collections if item["name"] == _COLLECTION)
        found = [item["version"] for item in versions if _VERSION.fullmatch(item["version"])]
    except (ValueError, KeyError, TypeError, StopIteration) as error:
        raise MalformedPayloadError("The payload is not the index of ATT&CK releases.") from error
    if not found:
        raise MalformedPayloadError("The index lists no ATT&CK release.")
    return str(max(found, key=version_key))


def parse_release(content: bytes) -> Release:
    try:
        items = {item["id"]: item for item in json.loads(content)["objects"]}
        collection = _only(items, "x-mitre-collection")
        version = collection["x_mitre_version"]
        released_at = datetime.fromisoformat(collection["modified"])
        listed = {entry["object_ref"] for entry in collection["x_mitre_contents"]}
        notice = _only(items, "marking-definition")["definition"]["statement"]
    except (ValueError, KeyError, TypeError) as error:
        raise MalformedPayloadError("The payload is not an ATT&CK release.") from error
    if missing := len(listed - items.keys()):
        raise PartialPayloadError(
            f"The ATT&CK release lacks {missing} of the {len(listed)} objects it lists."
        )

    objects: dict[str, AttackObject] = {}
    relationships = []
    rejected = []
    links = _Links(items)
    for stix_id, item in items.items():
        try:
            if item["type"] in _KINDS:
                objects[stix_id] = _object(item, links)
        except (ValueError, KeyError, TypeError) as error:
            rejected.append(RejectedRecord(stix_id, _reason(error)))
    for item in links.relationships:
        try:
            relationships.append(_relationship(item, objects))
        except (ValueError, KeyError, TypeError) as error:
            rejected.append(RejectedRecord(item["id"], _reason(error)))
    if not objects or not relationships:
        raise PartialPayloadError("The ATT&CK release holds no valid objects or no valid relationships.")
    return Release(
        version, released_at, notice, tuple(objects.values()), tuple(relationships), tuple(rejected)
    )


def _only(items: Mapping[str, dict[str, Any]], kind: str) -> dict[str, Any]:
    (found,) = (item for item in items.values() if item["type"] == kind)
    return found


def _reason(error: Exception) -> str:
    return f"The field {error} is missing." if isinstance(error, KeyError) else str(error)


class _Links:
    """What the relationships of a release say. Some of them are stored as fields of an object."""

    def __init__(self, items: Mapping[str, dict[str, Any]]) -> None:
        found = [item for item in items.values() if item["type"] == "relationship"]
        as_fields = {_PARENT, _REPLACEMENT}
        self.relationships = [
            item for item in found if item.get("relationship_type") not in _NOT_COLLECTED | as_fields
        ]
        self._targets = {
            (item["relationship_type"], item["source_ref"]): _attack_id(items[item["target_ref"]])
            for item in found
            if item.get("relationship_type") in as_fields
        }
        self._tactics = {
            item["x_mitre_shortname"]: _attack_id(item)
            for item in items.values()
            if item["type"] == "x-mitre-tactic"
        }

    def target(self, relationship: str, item: Mapping[str, Any]) -> str | None:
        return self._targets.get((relationship, item["id"]))

    def tactics(self, item: Mapping[str, Any]) -> tuple[str, ...]:
        phases = item.get("kill_chain_phases", [])
        return tuple(self._tactics[phase["phase_name"]] for phase in phases)


def _site_entry(item: Mapping[str, Any]) -> Mapping[str, Any]:
    for reference in item.get("external_references", []):
        if reference["source_name"] == _SITE:
            entry: Mapping[str, Any] = reference
            return entry
    raise ValueError("The object has no ATT&CK ID.")


def _attack_id(item: Mapping[str, Any]) -> str:
    return str(_site_entry(item)["external_id"])


def _object(item: Mapping[str, Any], links: _Links) -> AttackObject:
    names = item.get("aliases") or item.get("x_mitre_aliases") or []
    return AttackObject(
        stix_id=item["id"],
        kind=_KINDS[item["type"]],
        attack_id=_attack_id(item),
        name=item["name"],
        description=item.get("description", "").strip(),
        aliases=tuple(name for name in names if name != item["name"]),
        tactics=links.tactics(item),
        platforms=tuple(item.get("x_mitre_platforms", [])),
        parent_id=links.target(_PARENT, item),
        replaced_by=links.target(_REPLACEMENT, item),
        revoked=item.get("revoked", False),
        deprecated=item.get("x_mitre_deprecated", False),
        url=_site_entry(item)["url"],
        updated_at=datetime.fromisoformat(item["modified"]),
        references=_references(item),
    )


def _relationship(item: Mapping[str, Any], objects: Mapping[str, AttackObject]) -> AttackRelationship:
    source, target = objects.get(item["source_ref"]), objects.get(item["target_ref"])
    if source is None or target is None:
        raise ValueError("The relationship names an object that is not in the release.")
    # Without a report to cite, the evidence is MITRE's own page about the object.
    own_page = AttackReference("MITRE ATT&CK", f"{source.name}, {source.attack_id}", source.url)
    return AttackRelationship(
        stix_id=item["id"],
        type=AttackRelationshipType(item["relationship_type"]),
        source=source.stix_id,
        target=target.stix_id,
        description=item.get("description", "").strip(),
        references=_references(item) or (own_page,),
    )


def _references(item: Mapping[str, Any]) -> tuple[AttackReference, ...]:
    """The cited reports. Entries without an address only explain an alias."""
    return tuple(
        AttackReference(entry["source_name"], entry.get("description", ""), entry["url"])
        for entry in item.get("external_references", [])
        if entry["source_name"] != _SITE and re.match("https?://", entry.get("url", ""))
    )
