from http import HTTPStatus
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from locate.application.use_cases.resolve_current_user import ResolveCurrentUserUseCase
from locate.domain.user import AuthenticatedUser

_BEARER = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_BEARER)],
) -> AuthenticatedUser:
    if credentials is not None and len(request.headers.getlist("authorization")) == 1:
        resolver: ResolveCurrentUserUseCase | None = request.app.state.resolve_current_user
        if resolver is None:
            raise HTTPException(
                HTTPStatus.SERVICE_UNAVAILABLE, "Проверка токена временно недоступна"
            )
        user = resolver.execute(credentials.credentials)
        if user is not None:
            return user
    raise HTTPException(
        HTTPStatus.UNAUTHORIZED, "Требуется Bearer-токен", headers={"WWW-Authenticate": "Bearer"}
    )


CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]
