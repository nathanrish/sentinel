"""TLS certificates that sources link to malware."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from sentinel.api.caching import shared_cache
from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.api.routes.attack import AttackLink
from sentinel.intelligence import attack_queries, certificates
from sentinel.intelligence.domain import AttackKind
from sentinel.provenance.domain import Classification

router = APIRouter(prefix="/certificates", tags=["certificates"], dependencies=[Depends(shared_cache())])


class Certificate(BaseModel):
    # The fingerprint.
    sha1: str
    listed_at: datetime
    # The source's words. They may hold an address, so show them defanged.
    reason: str
    # The malware family, if the reason names one.
    family: str | None
    # ATT&CK software that shares a name with the family. That does not make them the same.
    software: list[AttackLink]
    source_name: str
    source_url: str
    classification: Classification
    observed_at: datetime


class CertificatePage(BaseModel):
    items: list[Certificate]
    total: int
    limit: int
    offset: int


class CertificateQuery(BaseModel):
    # A fingerprint or its first 8 characters or more, or a part of a family's name.
    search: str | None = Field(default=None, max_length=100)
    # The ATT&CK ID of a software entry.
    software: str | None = Field(default=None, pattern=r"^S\d{4}$")
    limit: int = Field(default=25, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=100_000)


@router.get("", responses={404: {"model": Problem}})
def get_certificates(session: SessionDep, query: Annotated[CertificateQuery, Query()]) -> CertificatePage:
    """List the certificates that a source lists now, newest first."""
    release = next(iter(attack_queries.list_releases(session)), None)
    software = None
    if query.software:
        if release:
            software = attack_queries.get_object(session, release, AttackKind.SOFTWARE, query.software)
        if software is None:
            raise HTTPException(404, f"SENTINEL has no ATT&CK software {query.software}.")
    found, total = certificates.list_certificates(
        session,
        release,
        search=query.search.strip() if query.search else None,
        software=software,
        limit=query.limit,
        offset=query.offset,
    )
    return CertificatePage(
        items=[
            Certificate(
                sha1=item.row.sha1,
                listed_at=item.row.listed_at,
                reason=item.row.reason,
                family=item.row.family,
                software=[AttackLink.model_validate(entry) for entry in item.software],
                source_name=item.source.name,
                source_url=item.source.homepage_url,
                classification=Classification(item.row.classification),
                observed_at=item.row.observed_at,
            )
            for item in found
        ],
        total=total,
        limit=query.limit,
        offset=query.offset,
    )
