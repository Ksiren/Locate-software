from http import HTTPStatus
from typing import TypedDict

from fastapi import APIRouter, HTTPException, Response
from pydantic import ConfigDict, with_config

from locate.application.use_cases.edit_claim import (
    ClaimEditForbidden,
    ClaimNotFound,
    EditClaimUseCase,
)
from locate.domain.claim import ClaimAlreadyDecided
from locate.domain.claim_edit import ClaimEdit, EmptyClaimEdit
from locate.presentation.api.claim_fields import ClaimId, ClaimText
from locate.presentation.api.current_user import CurrentUser
from locate.presentation.api.json_body_route import JsonBodyRoute
from locate.presentation.api.schemas import ErrorResponse


@with_config(ConfigDict(extra="forbid", json_schema_extra={"minProperties": 1}))
class EditClaimRequest(TypedDict, total=False):
    applicant_details: ClaimText
    ownership_evidence: ClaimText


def claim_edit_router(edit_claim: EditClaimUseCase | None) -> APIRouter:
    router = APIRouter(route_class=JsonBodyRoute)
    errors = {status: {"model": ErrorResponse} for status in (401, 403, 404, 409, 415, 422, 503)}

    @router.patch(
        "/claims/{claim_id}",
        status_code=HTTPStatus.NO_CONTENT,
        response_class=Response,
        responses=errors,
    )
    def edit(claim_id: ClaimId, body: EditClaimRequest, current_user: CurrentUser) -> None:
        if edit_claim is None:
            raise HTTPException(HTTPStatus.SERVICE_UNAVAILABLE, "Правка заявки временно недоступна")
        try:
            edit_claim.execute(current_user, claim_id, ClaimEdit(**body))
        except EmptyClaimEdit:
            raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, "Укажите поле заявки") from None
        except ClaimEditForbidden:
            raise HTTPException(HTTPStatus.FORBIDDEN, "Правка доступна только заявителю") from None
        except ClaimNotFound:
            raise HTTPException(HTTPStatus.NOT_FOUND, "Заявка не найдена") from None
        except ClaimAlreadyDecided as error:
            raise HTTPException(HTTPStatus.CONFLICT, str(error)) from None

    return router
