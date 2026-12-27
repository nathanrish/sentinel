"""The dataset holds what was known at the cutoff, and nothing later."""

import io
import zipfile
from dataclasses import replace
from datetime import date
from http import HTTPStatus
from pathlib import Path

import pytest
from tests.research_data import Files, kev, record

from sentinel.forecasting.listing import Outcome, outcome
from sentinel.ingestion.adapters import cve_list, epss
from sentinel.ingestion.adapters.epss import ScoreFile
from sentinel.ingestion.domain import FetchError, MalformedPayloadError
from sentinel.ingestion.new_cves import LeakageError
from sentinel.research import dataset
from sentinel.research.archives import Archives

DAY_0, DAY_1, DAY_2 = date(2025, 3, 10), date(2025, 3, 11), date(2025, 3, 12)
LATER = date(2025, 6, 1)
CVE = "CVE-2025-0001"
EARLY = record(CVE, "2025-03-10T09:00:00Z", "2025-03-10T09:00:00Z")
ASSESSED = record(CVE, "2025-03-10T09:00:00Z", "2025-03-11T20:00:00Z", exploitation="active")


def files(*, first: bytes = EARLY, second: bytes | None = None) -> Files:
    return Files({DAY_0: {CVE: first}, DAY_1: {CVE: second} if second else {}}, {DAY_1: {CVE: 0.02}})


@pytest.mark.case("P1-01.1")
@pytest.mark.parametrize(
    ("catalogue_date", "expected"),
    [(date(2025, 4, 9), Outcome.PENDING), (date(2025, 4, 10), Outcome.NOT_LISTED)],
)
def test_outcome_is_pending_until_day_30_has_passed(catalogue_date: date, expected: Outcome) -> None:
    assert outcome(DAY_0, None, catalogue_date) is expected


@pytest.mark.parametrize(
    ("listed_on", "expected"),
    [
        (DAY_2, Outcome.LISTED),
        (date(2025, 4, 9), Outcome.LISTED),
        (date(2025, 4, 10), Outcome.NOT_LISTED),
    ],
)
def test_days_2_to_30_count(listed_on: date, expected: Outcome) -> None:
    assert outcome(DAY_0, listed_on, LATER) is expected


@pytest.mark.case("P1-01.2")
@pytest.mark.parametrize("listed_on", [date(2025, 3, 1), DAY_0, DAY_1])
def test_cve_in_kev_at_the_cutoff_is_left_out(listed_on: date) -> None:
    built = dataset.build(files(), [kev(CVE, listed_on)], LATER, DAY_0, DAY_0)

    assert built.examples == ()
    assert built.left_out == {"in KEV by the cutoff": 1}


@pytest.mark.case("P1-01.3")
def test_input_from_after_the_cutoff_stops_the_build() -> None:
    class MisfiledScores(Files):
        def scores(self, day: date) -> ScoreFile | None:
            return super().scores(DAY_2)

    source = MisfiledScores({DAY_0: {CVE: EARLY}, DAY_1: {}}, {DAY_2: {CVE: 0.9}})

    with pytest.raises(LeakageError, match="EPSS file"):
        dataset.build(source, [], LATER, DAY_0, DAY_0)


def test_version_from_just_after_the_cutoff_is_not_used() -> None:
    changed_later = record(CVE, "2025-03-10T09:00:00Z", "2025-03-12T00:00:01Z", exploitation="active")

    (example,) = dataset.build(files(second=changed_later), [], LATER, DAY_0, DAY_0).examples
    without_earlier = dataset.build(files(first=changed_later), [], LATER, DAY_0, DAY_0)

    assert example.exploitation == "none"
    assert without_earlier.examples == ()
    assert without_earlier.left_out == {"no readable version from before the cutoff": 1}


@pytest.mark.case("P1-01.4", "P2-01.1")
def test_record_is_the_version_of_the_cutoff() -> None:
    after_the_cutoff = record(CVE, "2025-03-10T09:00:00Z", "2025-03-20T09:00:00Z", exploitation="poc")
    source = Files(
        {DAY_0: {CVE: EARLY}, DAY_1: {CVE: ASSESSED}, DAY_2: {CVE: after_the_cutoff}},
        {DAY_1: {CVE: 0.02}, DAY_2: {CVE: 0.9}},
    )

    (example,) = dataset.build(
        source, [kev("CVE-2020-1", DAY_1), kev("CVE-2020-2", DAY_2)], LATER, DAY_0, DAY_0
    ).examples

    assert (example.exploitation, example.epss) == ("active", 0.02)
    # The entry of day 2 was not known. "Acme Inc." and "Acme" are one vendor.
    assert example.vendor_kev_entries == 1
    assert (example.references, example.reference_tags) == (1, "patch")


@pytest.mark.case("P1-01.5")
def test_day_without_a_file_is_left_out_and_counted() -> None:
    source = Files({DAY_0: {CVE: EARLY}, DAY_1: {}}, {})

    built = dataset.build(source, [], LATER, DAY_0, DAY_1)

    assert built.examples == ()
    assert built.left_out == {"days without a file": 2}


@pytest.mark.case("P1-01.6")
def test_same_input_gives_the_same_file(tmp_path: Path) -> None:
    built = [dataset.build(files(second=ASSESSED), [], LATER, DAY_0, DAY_0) for _ in range(2)]
    hashes = [dataset.write(item.examples, tmp_path / str(number)) for number, item in enumerate(built)]

    assert hashes[0] == hashes[1]
    assert (tmp_path / "0").read_bytes() == (tmp_path / "1").read_bytes()
    assert dataset.read(tmp_path / "0") == (built[0].examples, hashes[0])


def test_missing_values_survive_the_file(tmp_path: Path) -> None:
    (example,) = dataset.build(files(), [], LATER, DAY_0, DAY_0).examples
    bare = replace(example, epss=None, cvss_score=None)
    dataset.write([bare], tmp_path / "bare")

    assert dataset.read(tmp_path / "bare")[0] == (bare,)


def test_download_keeps_files_and_reports_missing_ones(tmp_path: Path) -> None:
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as archive:
        archive.writestr(f"deltaCves/{CVE}.json", EARLY)
        archive.writestr("deltaCves/delta.json", "{}")
    asked = []

    def fetch(url: str) -> bytes:
        asked.append(url)
        if url == epss.file_url(DAY_0):
            raise FetchError("forbidden", HTTPStatus.FORBIDDEN)
        return content.getvalue()

    archives = Archives(tmp_path)

    assert archives.download(DAY_0, DAY_0, fetch) == [epss.file_url(DAY_0)]
    assert archives.records(DAY_0) == {CVE: EARLY}
    assert archives.scores(DAY_0) is None
    assert archives.records(DAY_1) is None
    archives.download(DAY_0, DAY_0, fetch)
    assert asked.count(cve_list.changes_url(DAY_0)) == 1


def test_broken_archive_is_refused(tmp_path: Path) -> None:
    archives = Archives(tmp_path)
    archives.records_path(DAY_0).write_bytes(b"not a zip")

    with pytest.raises(MalformedPayloadError):
        archives.records(DAY_0)
