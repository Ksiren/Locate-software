from collections.abc import Callable, Coroutine
from http import HTTPStatus
from typing import Any

from fastapi import HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute

_JSON_TYPE = "application/json"
_EXPECTED_JSON = "Требуется JSON в теле запроса"
_INVALID_CREDENTIAL_FIELDS = "Проверьте поля запроса"


class CredentialsRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
            if media_type != _JSON_TYPE:
                raise HTTPException(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, _EXPECTED_JSON)
            if request.query_params:
                raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, _INVALID_CREDENTIAL_FIELDS)
            try:
                return await handler(request)
            except RequestValidationError:
                raise HTTPException(
                    HTTPStatus.UNPROCESSABLE_ENTITY, _INVALID_CREDENTIAL_FIELDS
                ) from None

        return handle
