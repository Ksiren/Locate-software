from http import HTTPStatus
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from locate.domain.access_token import has_token_format

_BEARER = HTTPBearer(auto_error=False)


def bearer_challenge() -> HTTPException:
    return HTTPException(
        HTTPStatus.UNAUTHORIZED, "Требуется Bearer-токен", headers={"WWW-Authenticate": "Bearer"}
    )


async def get_bearer_token(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_BEARER)],
) -> str:
    headers = request.headers.getlist("authorization")
    if credentials is None or len(headers) != 1:
        raise bearer_challenge()
    token_field = headers[0].rstrip(" \t").partition(" ")[2]
    token = token_field.lstrip(" ")
    if not has_token_format(token):
        raise bearer_challenge()
    return token


BearerToken = Annotated[str, Depends(get_bearer_token)]
