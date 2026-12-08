from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from locate.application.claim_details import ClaimDetails
from locate.application.use_cases.get_claim import GetClaimUseCase
from locate.domain.claim_access import ClaimReadingForbidden
from locate.presentation.api.claim_errors import claim_reading_forbidden, claim_reading_unavailable
from locate.presentation.api.current_user import CurrentUser
from locate.presentation.api.schemas import ErrorResponse

_ClaimId = Annotated[int, Path(gt=0, le=2**63 - 1)]


def claim_details_router(get_claim: GetClaimUseCase | None) -> APIRouter:
    router = APIRouter()
    errors = {status: {"model": ErrorResponse} for status in (401, 403, 404, 503)}

    @router.get("/claims/{claim_id}", responses=errors)
    def get(claim_id: _ClaimId, current_user: CurrentUser) -> ClaimDetails:
        if get_claim is None:
            raise claim_reading_unavailable()
        try:
            claim = get_claim.execute(current_user, claim_id)
        except ClaimReadingForbidden:
            raise claim_reading_forbidden() from None
        if claim is None:
            raise HTTPException(HTTPStatus.NOT_FOUND, "Заявка не найдена")
        return claim

    return router
