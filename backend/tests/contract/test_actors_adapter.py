import pytest
from tests.actor_data import EXCERPT, REPORT, actor, actor_list

from sentinel.ingestion.adapters.misp_actors import parse_actors
from sentinel.ingestion.domain import MalformedPayloadError
from sentinel.intelligence.domain import ActorRecord


@pytest.mark.case("G2-02.3")
def test_recorded_actors_are_read_with_their_names_and_reports() -> None:
    file = parse_actors(EXCERPT.read_bytes())
    assert (file.version, file.released_at) == ("Version 365", None)
    actors = {record.value.name: record.value for record in file.records}
    assert set(actors) == {"APT28", "IRIDIUM", "Sandworm", "FOXY PANDA"}
    assert {"Pawn Storm", "Forest Blizzard"} <= set(actors["APT28"].aliases)
    assert len(actors["APT28"].report_urls) > 50
    assert actors["IRIDIUM"].aliases == ()
    (rejected,) = file.rejected
    assert rejected.reason == "invalid fields: meta.refs"


@pytest.mark.case("G2-02.3")
def test_repeated_names_and_reports_count_once() -> None:
    (record,) = parse_actors(actor_list(actor(1, "A", "A", "B ", "B", refs=[REPORT, REPORT]))).records
    assert record.value == ActorRecord("A", ("B",), (REPORT,))


@pytest.mark.case("G2-02.3")
@pytest.mark.parametrize(
    "broken",
    [
        actor(2, ""),
        actor(2, "B", refs=["javascript:alert(1)"]),
        actor(2, "B") | {"uuid": "2"},
        actor(1, "B"),
        {"value": "B"},
    ],
)
def test_a_malformed_actor_is_rejected_alone(broken: dict[str, object]) -> None:
    file = parse_actors(actor_list(actor(1, "A"), broken))
    assert (len(file.records), len(file.rejected)) == (1, 1)


@pytest.mark.case("G2-02.3")
@pytest.mark.parametrize("content", [b"<html>", b"{}", actor_list()])
def test_another_file_is_refused(content: bytes) -> None:
    with pytest.raises(MalformedPayloadError):
        parse_actors(content)
