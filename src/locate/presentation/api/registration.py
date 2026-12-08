from http import HTTPStatus

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from locate.application.use_cases.register_user import LoginAlreadyExists, RegisterUserUseCase
from locate.presentation.api.credentials_route import CredentialsRoute

_REGISTER_PATH = "/auth/register"
_LOGIN_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"
_LOGIN_TAKEN = "Логин уже занят"
_DATABASE_UNAVAILABLE = "Регистрация временно недоступна"
_BLANK_PASSWORD = "Пароль не может состоять только из пробелов"


class RegistrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    login: str = Field(min_length=3, max_length=64, pattern=_LOGIN_PATTERN)
    password: SecretStr = Field(min_length=15, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        password = value.get_secret_value()
        if password.isspace():
            raise ValueError(_BLANK_PASSWORD)
        password.encode("utf-8")
        return value


class RegistrationResponse(BaseModel):
    id: int


class RegistrationError(BaseModel):
    detail: str


def registration_router(registration: RegisterUserUseCase | None) -> APIRouter:
    router = APIRouter(route_class=CredentialsRoute)
    errors = {
        status: {"model": RegistrationError}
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
