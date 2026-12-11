"""HTTP-маршруты M3; идентификацию пользователя предоставляет M1."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from locate.application.use_cases.review import (
    DecideClaimUseCase,
    IssueItemUseCase,
    ReviewClaimUseCase,
    ReviewConflict,
    ReviewForbidden,
    ReviewNotFound,
)
from locate.domain.claim import Claim, ClaimStatus
from locate.domain.issuance import Issuance
from locate.presentation.api.claim_fields import ClaimId, ClaimText
from locate.presentation.api.current_user import CurrentUser
from locate.presentation.api.item_requests import ItemId
from locate.presentation.api.json_body_route import JsonBodyRoute

MAX_DB_ID = 2**63 - 1
BodyId = Annotated[int, Field(strict=True, gt=0, le=MAX_DB_ID)]


class ClaimDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    rejection_reason: ClaimText | None = None

    @model_validator(mode="after")
    def validate_reason(self) -> "ClaimDecisionRequest":
        if self.decision == "rejected":
            if not self.rejection_reason or not self.rejection_reason.strip():
                raise ValueError("Нужна причина отказа")
        elif self.rejection_reason is not None:
            raise ValueError("Причина отказа допустима только при отклонении")
        return self


class ClaimDecisionResponse(BaseModel):
    id: int
    status: ClaimStatus
    rejection_reason: str | None


class ClaimReviewResponse(ClaimDecisionResponse):
    item_id: int
    author_id: int
    applicant_details: str
    ownership_evidence: str
    hidden_features: str


class IssuanceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: BodyId


class IssuanceResponse(BaseModel):
    id: int
    item_id: int
    claim_id: int
    recipient_id: int
    issued_by_id: int
    issued_at: datetime


def create_review_router(
    review_claim: ReviewClaimUseCase,
    decide_claim: DecideClaimUseCase,
    issue_item: IssueItemUseCase,
) -> APIRouter:
    router = APIRouter(tags=["review"])
    write_routes = APIRouter(route_class=JsonBodyRoute)

    @router.get("/claims/{claim_id}/review")
    def review(claim_id: ClaimId, actor: CurrentUser) -> ClaimReviewResponse:
        result = _handle(review_claim.execute, actor, claim_id)
        return ClaimReviewResponse(
            **asdict(result.claim), hidden_features=result.item.hidden_features
        )

    @write_routes.post("/claims/{claim_id}/decision")
    def decide(
        claim_id: ClaimId, payload: ClaimDecisionRequest, actor: CurrentUser
    ) -> ClaimDecisionResponse:
        result: Claim = _handle(
            decide_claim.execute,
            actor,
            claim_id,
            ClaimStatus(payload.decision),
            payload.rejection_reason,
        )
        return ClaimDecisionResponse(
            id=result.id, status=result.status, rejection_reason=result.rejection_reason
        )

    @write_routes.post("/items/{item_id}/issuances", status_code=201)
    def issue(item_id: ItemId, payload: IssuanceRequest, actor: CurrentUser) -> IssuanceResponse:
        result: Issuance = _handle(issue_item.execute, actor, item_id, payload.claim_id)
        return IssuanceResponse(**asdict(result))

    router.include_router(write_routes)
    return router


def _handle[**P, T](action: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    try:
        return action(*args, **kwargs)
    except ReviewForbidden as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ReviewNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ReviewConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
