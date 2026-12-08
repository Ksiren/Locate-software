from http import HTTPStatus

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from locate.application.use_cases.issue_token import IssuedToken, IssueTokenUseCase
from locate.presentation.api.credentials import CredentialError, LoginName
from locate.presentation.api.credentials_route import CredentialsRoute


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    login: LoginName
    password: SecretStr = Field(max_length=128)


def login_router(issue_token: IssueTokenUseCase | None) -> APIRouter:
    router = APIRouter(route_class=CredentialsRoute)
    errors = {status: {"model": CredentialError} for status in (401, 415, 422, 503)}

    @router.post("/auth/get_token", responses=errors)
    def login(body: LoginRequest, response: Response) -> IssuedToken:
        if issue_token is None:
            raise HTTPException(HTTPStatus.SERVICE_UNAVAILABLE, "Вход временно недоступен")
        token = issue_token.execute(body.login, body.password.get_secret_value())
        if token is None:
            raise HTTPException(HTTPStatus.UNAUTHORIZED, "Неверный логин или пароль")
        response.headers["Cache-Control"] = "no-store"
        return token

    return router
