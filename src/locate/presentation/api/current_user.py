from http import HTTPStatus
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from locate.application.use_cases.resolve_current_user import ResolveCurrentUserUseCase
from locate.domain.user import AuthenticatedUser
from locate.presentation.api.bearer import BearerToken, bearer_challenge


def get_current_user(request: Request, token: BearerToken) -> AuthenticatedUser:
    resolver: ResolveCurrentUserUseCase | None = request.app.state.resolve_current_user
    if resolver is None:
        raise HTTPException(HTTPStatus.SERVICE_UNAVAILABLE, "Проверка токена временно недоступна")
    user = resolver.execute(token)
    if user is None:
        raise bearer_challenge()
    return user


CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]
