from http import HTTPStatus

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from locate.application.use_cases.register_user import LoginAlreadyExists, RegisterUserUseCase
from locate.presentation.api.credentials import CredentialError, LoginName
from locate.presentation.api.json_body_route import JsonBodyRoute

_REGISTER_PATH = "/auth/register"
_LOGIN_TAKEN = "Логин уже занят"
_DATABASE_UNAVAILABLE = "Регистрация временно недоступна"
_WHITESPACE_ONLY_ERROR = "Пароль не может состоять только из пробелов"


class RegistrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    login: LoginName
    password: SecretStr = Field(min_length=15, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        password = value.get_secret_value()
        if password.isspace():
            raise ValueError(_WHITESPACE_ONLY_ERROR)
        password.encode("utf-8")
        return value


class RegistrationResponse(BaseModel):
    id: int


def registration_router(registration: RegisterUserUseCase | None) -> APIRouter:
    router = APIRouter(route_class=JsonBodyRoute)
    errors = {
        status: {"model": CredentialError}
        for status in (
            HTTPStatus.CONFLICT,
            HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
            HTTPStatus.UNPROCESSABLE_ENTITY,
            HTTPStatus.SERVICE_UNAVAILABLE,
        )
    }

    @router.post(_REGISTER_PATH, status_code=HTTPStatus.CREATED, responses=errors)
    def register(body: RegistrationRequest) -> RegistrationResponse:
        if registration is None:
            raise HTTPException(HTTPStatus.SERVICE_UNAVAILABLE, _DATABASE_UNAVAILABLE)
        try:
            user_id = registration.execute(body.login, body.password.get_secret_value())
        except LoginAlreadyExists:
            raise HTTPException(HTTPStatus.CONFLICT, _LOGIN_TAKEN) from None
        return RegistrationResponse(id=user_id)

    return router
