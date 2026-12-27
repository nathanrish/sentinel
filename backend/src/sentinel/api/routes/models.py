"""Which trained model makes the forecasts. An administrator decides."""

from datetime import UTC, date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StringConstraints

from sentinel.accounts import service as accounts
from sentinel.accounts.domain import Outcome
from sentinel.api.access import AdministratorDep, AnalystDep, WriterDep, action_name
from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem
from sentinel.forecasting import registry

router = APIRouter(prefix="/models", tags=["models"])

_GUARDED: dict[int | str, dict[str, Any]] = {401: {"model": Problem}, 403: {"model": Problem}}


class TrainedModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: str
    trained_until: date
    dataset_sha256: str


class ModelPromotion(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    model_version: str
    replaces: str
    reason: str
    author: str
    at: datetime


class ModelRegistry(BaseModel):
    # The version that makes the next forecast.
    serving: str
    models: list[TrainedModel]
    # The newest first. Empty while the first model serves.
    promotions: list[ModelPromotion]


class PromotionRequest(BaseModel):
    model_version: str
    # The version that served when the person decided.
    replaces: str
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


@router.get("/kev-30-days", responses=_GUARDED)
def get_listing_models(session: SessionDep, _: AnalystDep) -> ModelRegistry:
    """The models that forecast which new CVEs enter KEV within 30 days."""
    return ModelRegistry(
        serving=registry.serving_version(session),
        models=[TrainedModel.model_validate(model) for model in registry.shipped_models().values()],
        promotions=[ModelPromotion.model_validate(item) for item in registry.promotions(session)],
    )


@router.post("/kev-30-days/promotions", status_code=201, responses={**_GUARDED, 409: {"model": Problem}})
def promote_listing_model(
    wanted: PromotionRequest, request: Request, member: AdministratorDep, writer: WriterDep
) -> ModelRegistry:
    """Let a model make the next forecasts. To go back, promote the earlier one again."""
    now = datetime.now(UTC)
    try:
        registry.promote(
            writer,
            wanted.model_version,
            replaces=wanted.replaces,
            reason=wanted.reason,
            account_id=member.id,
            now=now,
        )
    except registry.PromotionError as error:
        raise HTTPException(409, str(error)) from error
    accounts.record(
        writer,
        member,
        action_name(request),
        Outcome.DONE,
        target=f"{wanted.replaces} to {wanted.model_version}",
        request_id=request.state.request_id,
        now=now,
    )
    writer.flush()
    return get_listing_models(writer, member)
