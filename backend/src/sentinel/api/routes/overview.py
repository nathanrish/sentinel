"""Everything the command center shows about vulnerabilities, in one answer."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends

from sentinel.api.caching import shared_cache
from sentinel.api.dependencies import SessionDep
from sentinel.intelligence.overview import Overview, read_overview

router = APIRouter(prefix="/overview", tags=["overview"], dependencies=[Depends(shared_cache())])


@router.get("")
def get_overview(session: SessionDep) -> Overview:
    """Totals over all CVEs, and every CVE that CISA lists as exploited, as of the last collection."""
    return read_overview(session, datetime.now(UTC))
