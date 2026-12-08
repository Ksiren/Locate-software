from http import HTTPStatus

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from locate.application.use_cases.submit_claim import (
    ApplicantRoleRequired,
    ItemNotFound,
    SubmitClaimUseCase,
    SubmittedClaim,
)
from locate.domain.claim_submission import ClaimSubmission
from locate.domain.item import ItemNotOnHold
from locate.presentation.api.current_user import CurrentUser
from locate.presentation.api.json_body_route import JsonBodyRoute
from locate.presentation.api.schemas import ErrorResponse

_MAX_ITEM_ID = 2**63 - 1


class SubmitClaimRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: int = Field(strict=True, gt=0, le=_MAX_ITEM_ID)
    applicant_details: str
    ownership_evidence: str

    @field_validator("applicant_details", "ownership_evidence")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if not value.strip() or "\0" in value:
            raise ValueError("Требуется непустой текст без нулевого символа")
        value.encode("utf-8")
        return value


def claim_submission_router(submit_claim: SubmitClaimUseCase | None) -> APIRouter:
    router = APIRouter(route_class=JsonBodyRoute)
    errors = {status: {"model": ErrorResponse} for status in (401, 403, 404, 409, 415, 422, 503)}

    @router.post("/claims", status_code=HTTPStatus.CREATED, responses=errors)
    def submit(body: SubmitClaimRequest, current_user: CurrentUser) -> SubmittedClaim:
        if submit_claim is None:
            raise HTTPException(HTTPStatus.SERVICE_UNAVAILABLE, "Подача заявки временно недоступна")
        submission = ClaimSubmission(
            item_id=body.item_id,
            applicant_details=body.applicant_details,
            ownership_evidence=body.ownership_evidence,
        )
        try:
            return submit_claim.execute(current_user, submission)
        except ApplicantRoleRequired:
            raise HTTPException(
                HTTPStatus.FORBIDDEN, "Подавать заявки может только заявитель"
            ) from None
        except ItemNotFound:
            raise HTTPException(HTTPStatus.NOT_FOUND, "Вещь не найдена") from None
        except ItemNotOnHold:
            raise HTTPException(HTTPStatus.CONFLICT, "Вещь уже выдана") from None

    return router
