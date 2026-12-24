import json
from collections import Counter

import pytest
from tests.attack_data import EXCERPT, bundle, excerpt, find, index

from sentinel.ingestion.adapters.attack import newest_version, parse_release
from sentinel.ingestion.domain import MalformedPayloadError, PartialPayloadError
from sentinel.intelligence.domain import AttackKind


@pytest.mark.case("S5-01.1")
def test_every_object_is_read_and_retired_ones_are_marked() -> None:
    release = parse_release(EXCERPT.read_bytes())
    assert release.version == "20.2"
    assert release.copyright.startswith("Copyright 2015-2026, The MITRE Corporation.")
    assert release.rejected == ()
    assert Counter(item.kind for item in release.objects) == {
        AttackKind.TACTIC: 15,
        AttackKind.TECHNIQUE: 5,
        AttackKind.MITIGATION: 4,
        AttackKind.GROUP: 1,
        AttackKind.SOFTWARE: 1,
        AttackKind.CAMPAIGN: 1,
    }
    techniques = {item.attack_id: item for item in release.objects if item.kind is AttackKind.TECHNIQUE}
    assert {name for name, item in techniques.items() if item.revoked} == {"T1086", "T1174"}
    assert techniques["T1086"].replaced_by == "T1059.001"
    assert techniques["T1059.001"].parent_id == "T1059"
    assert techniques["T1190"].tactics == ("TA0001",)
    mitigations = [item for item in release.objects if item.kind is AttackKind.MITIGATION]
    assert {item.attack_id for item in mitigations if item.deprecated} == {"T1086", "T1174", "T1190"}


@pytest.mark.case("S5-01.1")
def test_relationships_carry_what_mitre_cites() -> None:
    release = parse_release(EXCERPT.read_bytes())
    assert Counter(str(item.type) for item in release.relationships) == {
        "uses": 4,
        "mitigates": 2,
        "attributed-to": 1,
    }
    for item in release.relationships:
        cited = [reference.name for reference in item.references]
        # MITRE cites no report for these mitigations, so its own page is the evidence.
        assert (cited == ["MITRE ATT&CK"]) == (item.type == "mitigates")
        assert all(reference.url.startswith("http") for reference in item.references)


def test_newest_release_ignores_betas_and_other_matrices() -> None:
    assert newest_version(index("9.0", "20.2", "20.10", "21.0-beta")) == "20.10"


@pytest.mark.parametrize("content", [b"", b"[]", b'{"collections": []}', index(), index("21.0-beta")])
def test_other_content_is_not_an_index(content: bytes) -> None:
    with pytest.raises(MalformedPayloadError):
        newest_version(content)


@pytest.mark.parametrize("content", [b"", b"[]", b'{"objects": []}', EXCERPT.read_bytes()[:-50]])
def test_other_content_is_not_a_release(content: bytes) -> None:
    with pytest.raises(MalformedPayloadError):
        parse_release(content)


def test_release_without_a_listed_object_is_refused() -> None:
    content = json.loads(EXCERPT.read_bytes())
    content["objects"].pop()
    with pytest.raises(PartialPayloadError, match="lacks 1 of the"):
        parse_release(json.dumps(content).encode())


def test_invalid_records_are_rejected_and_reported() -> None:
    items = excerpt()
    group = find(items, "intrusion-set", "APT28")
    del group["name"]
    link = next(item for item in items.values() if item.get("relationship_type") == "mitigates")
    link["relationship_type"] = "resembles"
    release = parse_release(bundle(items.values()))
    reasons = {item.record_id: item.reason for item in release.rejected}
    assert reasons[group["id"]] == "The field 'name' is missing."
    assert "resembles" in reasons[link["id"]]
    # The group's own relationships have nothing to point to.
    assert len(reasons) == 6
    assert len(release.relationships) == 2


def test_unsafe_reference_address_is_dropped() -> None:
    items = excerpt()
    technique = find(items, "attack-pattern", "Exploit Public-Facing Application")
    technique["external_references"].append({"source_name": "Odd", "url": "javascript:alert(1)"})
    release = parse_release(bundle(items.values()))
    assert all(reference.name != "Odd" for item in release.objects for reference in item.references)
