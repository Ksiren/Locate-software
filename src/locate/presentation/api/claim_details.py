from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from locate.application.use_cases.get_claim import (
    ClaimDetails,
    ClaimReadingForbidden,
    GetClaimUseCase,
)
from locate.presentation.api.current_user import CurrentUser
from locate.presentation.api.schemas import ErrorResponse

_ClaimId = Annotated[int, Path(gt=0, le=2**63 - 1)]


def claim_details_router(get_claim: GetClaimUseCase | None) -> APIRouter:
    router = APIRouter()
    errors = {status: {"model": ErrorResponse} for status in (401, 403, 404, 503)}

    @router.get("/claims/{claim_id}", responses=errors)
    def get(claim_id: _ClaimId, current_user: CurrentUser) -> ClaimDetails:
        if get_claim is None:
            raise HTTPException(HTTPStatus.SERVICE_UNAVAILABLE, "Чтение заявок временно недоступно")
        try:
            claim = get_claim.execute(current_user, claim_id)
        except ClaimReadingForbidden:
            raise HTTPException(
                HTTPStatus.FORBIDDEN, "Чтение заявок недоступно для этой роли"
            ) from None
        if claim is None:
            raise HTTPException(HTTPStatus.NOT_FOUND, "Заявка не найдена")
        return claim

    return router
