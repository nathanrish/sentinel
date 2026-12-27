"""Which trained model forecasts new CVEs, and who decided it (ADR-043)."""

import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from importlib.resources import files
from types import MappingProxyType

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from sentinel.accounts.models import Account
from sentinel.forecasting.listing import ListingModel
from sentinel.platform.db import Base

# Served until a person promotes another one. It won the declared test.
FIRST_MODEL = "kev-30d-logistic/1"


class ListingModelPromotion(Base):
    """A person's decision that a model makes the forecasts from now on. The newest one counts."""

    __tablename__ = "listing_model_promotions"
    __table_args__ = (CheckConstraint(r"reason ~ '\S'", name="reason"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    model_version: Mapped[str]
    replaces: Mapped[str]
    reason: Mapped[str]
    # Only people have accounts.
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


@dataclass(frozen=True, slots=True)
class Promotion:
    model_version: str
    replaces: str
    reason: str
    author: str
    at: datetime


class PromotionError(Exception):
    """The promotion does not fit what is served now."""


@cache
def shipped_models() -> Mapping[str, ListingModel]:
    """The models that came with this version of SENTINEL, by their version."""
    folder = files("sentinel.forecasting").joinpath("trained")
    models = [
        ListingModel(**json.loads(file.read_text(encoding="utf-8")))
        for file in folder.iterdir()
        if file.name.endswith(".json")
    ]
    return MappingProxyType({model.version: model for model in sorted(models, key=lambda item: item.version)})


def serving_version(session: Session) -> str:
    newest = select(ListingModelPromotion.model_version).order_by(ListingModelPromotion.id.desc()).limit(1)
    return session.scalar(newest) or FIRST_MODEL


def promote(
    session: Session, version: str, *, replaces: str, reason: str, account_id: uuid.UUID, now: datetime
) -> None:
    """Let a shipped model make the next forecasts. An earlier one is promoted again in the same way."""
    if version not in shipped_models():
        raise PromotionError("This version of SENTINEL has no such model.")
    # `replaces` is what the person saw. Somebody else may have promoted a model since.
    if serving_version(session) != replaces:
        raise PromotionError("Another model makes the forecasts by now.")
    if version == replaces:
        raise PromotionError("This model makes the forecasts already.")
    session.add(
        ListingModelPromotion(
            model_version=version, replaces=replaces, reason=reason, account_id=account_id, at=now
        )
    )


def promotions(session: Session) -> list[Promotion]:
    """Every decision, the newest first."""
    rows = session.execute(
        select(ListingModelPromotion, Account.name)
        .join(Account, Account.id == ListingModelPromotion.account_id)
        .order_by(ListingModelPromotion.id.desc())
    )
    return [Promotion(row.model_version, row.replaces, row.reason, name, row.at) for row, name in rows]
