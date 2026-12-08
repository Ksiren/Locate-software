from typing import Annotated

from fastapi import APIRouter, Query

from locate.application.claim_details import ClaimDetails
from locate.application.use_cases.list_claims import ListClaimsUseCase
from locate.domain.claim_access import ClaimReadingForbidden
from locate.presentation.api.claim_errors import claim_reading_forbidden, claim_reading_unavailable
from locate.presentation.api.current_user import CurrentUser
from locate.presentation.api.schemas import ErrorResponse


def claim_list_router(list_claims: ListClaimsUseCase | None) -> APIRouter:
    router = APIRouter()
    errors = {status: {"model": ErrorResponse} for status in (401, 403, 503)}

    @router.get("/claims", responses=errors)
    def get_claims(
        current_user: CurrentUser, q: Annotated[str, Query(pattern=r"^[^\x00]*$")] = ""
    ) -> list[ClaimDetails]:
        if list_claims is None:
            raise claim_reading_unavailable()
        try:
            return list_claims.execute(current_user, q)
        except ClaimReadingForbidden:
            raise claim_reading_forbidden() from None

    return router
