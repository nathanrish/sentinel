"""The prediction ledger. Every table is append-only, enforced by a database trigger."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, TEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sentinel.intelligence.models import CompressedJson
from sentinel.platform.db import Base
from sentinel.provenance.models import SourceRun

_Timestamp = DateTime(timezone=True)


class Forecast(Base):
    __tablename__ = "forecasts"
    __table_args__ = (
        UniqueConstraint("week_start", "model_version"),
        CheckConstraint("issued_at < (week_start::timestamp AT TIME ZONE 'UTC')", name="issued_before_week"),
        CheckConstraint("extract(isodow FROM week_start) = 1", name="starts_on_monday"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    week_start: Mapped[date] = mapped_column(Date)
    model_version: Mapped[str]
    issued_at: Mapped[datetime] = mapped_column(_Timestamp)
    # The forecast uses nothing retrieved after this moment.
    data_cutoff: Mapped[datetime] = mapped_column(_Timestamp)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_runs.id"))
    dataset_sha256: Mapped[str]
    # The whole distribution follows from its mean and variance.
    mean: Mapped[float]
    variance: Mapped[float]
    interval_level: Mapped[float]
    lower: Mapped[int]
    upper: Mapped[int]

    outcome: Mapped["ForecastOutcome | None"] = relationship(viewonly=True)
    corrections: Mapped[list["ForecastCorrection"]] = relationship(
        viewonly=True, order_by="ForecastCorrection.id"
    )


class ForecastOutcome(Base):
    __tablename__ = "forecast_outcomes"

    forecast_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("forecasts.id"), primary_key=True)
    # The collection that showed the result. Its snapshot is the evidence.
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_runs.id"))
    scored_at: Mapped[datetime] = mapped_column(_Timestamp)
    count: Mapped[int]
    log_score: Mapped[float]
    absolute_error: Mapped[float]
    within_interval: Mapped[bool]

    run: Mapped[SourceRun] = relationship(viewonly=True)


class ForecastCorrection(Base):
    """A note on an error found after a forecast was issued. The forecast itself stays as it was."""

    __tablename__ = "forecast_corrections"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    forecast_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("forecasts.id"), index=True)
    recorded_at: Mapped[datetime] = mapped_column(_Timestamp)
    explanation: Mapped[str]


class WithheldForecast(Base):
    """A forecast that was due and could not be issued, with the first time each reason applied."""

    __tablename__ = "withheld_forecasts"
    __table_args__ = (UniqueConstraint("week_start", "model_version", "reason_code"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    week_start: Mapped[date] = mapped_column(Date)
    model_version: Mapped[str]
    recorded_at: Mapped[datetime] = mapped_column(_Timestamp)
    reason_code: Mapped[str]
    reason: Mapped[str]


class ListingForecastDay(Base):
    """What a model said about every CVE published on one day (ADR-033)."""

    __tablename__ = "listing_forecast_days"
    __table_args__ = (
        CheckConstraint(
            "issued_at >= ((published_on + 2)::timestamp AT TIME ZONE 'UTC')"
            " AND issued_at < ((published_on + 2)::timestamp AT TIME ZONE 'UTC') + interval '12 hours'",
            name="issued_in_time",
        ),
    )

    published_on: Mapped[date] = mapped_column(Date, primary_key=True)
    model_version: Mapped[str] = mapped_column(primary_key=True)
    issued_at: Mapped[datetime] = mapped_column(_Timestamp)
    # The collection of KEV that told which CVEs were already listed.
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_runs.id"))
    epss_model: Mapped[str]
    base_rate: Mapped[float]
    # By CVE ID, the probability of the model and of the benchmark.
    forecasts: Mapped[dict[str, Any]] = mapped_column(CompressedJson)


class ListingScore(Base):
    """How a day's forecasts turned out. The losses are sums over its CVEs, so that days can be added up."""

    __tablename__ = "listing_scores"
    __table_args__ = (
        ForeignKeyConstraint(
            ["published_on", "model_version"],
            ["listing_forecast_days.published_on", "listing_forecast_days.model_version"],
        ),
    )

    published_on: Mapped[date] = mapped_column(Date, primary_key=True)
    model_version: Mapped[str] = mapped_column(primary_key=True)
    # The collection of KEV that showed the result.
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_runs.id"))
    scored_at: Mapped[datetime] = mapped_column(_Timestamp)
    cves: Mapped[int]
    listed: Mapped[list[str]] = mapped_column(ARRAY(TEXT))
    expected: Mapped[float]
    log_loss: Mapped[float]
    benchmark_log_loss: Mapped[float]
    base_rate_log_loss: Mapped[float]


class WithheldListingForecast(Base):
    """A day that was not forecast in time, and never will be."""

    __tablename__ = "withheld_listing_forecasts"

    published_on: Mapped[date] = mapped_column(Date, primary_key=True)
    model_version: Mapped[str] = mapped_column(primary_key=True)
    recorded_at: Mapped[datetime] = mapped_column(_Timestamp)
    reason: Mapped[str]
