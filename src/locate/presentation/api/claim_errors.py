from http import HTTPStatus

from fastapi import HTTPException


def claim_reading_forbidden() -> HTTPException:
    return HTTPException(HTTPStatus.FORBIDDEN, "Чтение заявок недоступно для этой роли")


def claim_reading_unavailable() -> HTTPException:
    return HTTPException(HTTPStatus.SERVICE_UNAVAILABLE, "Чтение заявок временно недоступно")
