from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from locate.application.use_cases.revoke_token import RevokeTokenUseCase
from locate.presentation.api.bearer import BearerToken
from locate.presentation.api.credentials import CredentialError

_EMPTY_REQUEST_REQUIRED = "Для отзыва передайте только заголовок Authorization"


async def _revocation_token(request: Request, token: BearerToken) -> str:
    if request.query_params:
        raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, _EMPTY_REQUEST_REQUIRED)
    async for chunk in request.stream():
        if chunk:
            raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, _EMPTY_REQUEST_REQUIRED)
    return token


def token_revocation_router(revoke_token: RevokeTokenUseCase | None) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/auth/revoke",
        status_code=HTTPStatus.NO_CONTENT,
        response_class=Response,
        responses={status: {"model": CredentialError} for status in (401, 422, 503)},
    )
    def revoke(token: Annotated[str, Depends(_revocation_token)]) -> None:
        if revoke_token is None:
            raise HTTPException(HTTPStatus.SERVICE_UNAVAILABLE, "Отзыв токена временно недоступен")
        revoke_token.execute(token)

    return router
