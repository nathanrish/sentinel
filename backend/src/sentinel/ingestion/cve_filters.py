"""What the list of CVEs filters and sorts by. It combines the CVE List with NVD (ADR-021)."""

from collections.abc import Iterable, Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from sentinel.intelligence.domain import CvssScore, NvdAnalysis, main_score
from sentinel.intelligence.models import NvdBlockRow, read_nvd_entry

FILTER_COLUMNS = ("cvss_score", "cvss_severity", "cvss_version", "cvss_provider", "cwe_ids")


def filter_columns(record: Mapping[str, Any], nvd: NvdAnalysis | None) -> dict[str, Any]:
    """The values of FILTER_COLUMNS for a row of `cve_records`."""
    if record["rejected"]:
        nvd = None
    main = main_score(record["issuer"], [CvssScore(*score) for score in record["scores"]], nvd)
    cwe_ids = {cwe_id for _, cwe_id in record["weaknesses"]}.union(nvd.cwe_ids if nvd else ())
    return {
        "cvss_score": main and main.score,
        "cvss_severity": main and main.severity,
        "cvss_version": main and main.version,
        "cvss_provider": main and main.provider,
        "cwe_ids": sorted(cwe_ids),
    }


def stored_analyses(session: Session, cve_ids: Iterable[str]) -> dict[str, NvdAnalysis]:
    wanted = set(cve_ids)
    blocks = session.scalars(
        select(NvdBlockRow).where(NvdBlockRow.prefix.in_({cve_id[:-3] for cve_id in wanted}))
    )
    return {
        cve_id: read_nvd_entry(cve_id, entry)
        for block in blocks
        for digits, entry in block.entries.items()
        if (cve_id := block.prefix + digits) in wanted
    }
