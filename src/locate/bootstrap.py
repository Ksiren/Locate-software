"""Сборка HTTP-приложения и его зависимостей."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from argon2 import PasswordHasher
from argon2.profiles import RFC_9106_LOW_MEMORY
from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

from locate import __version__
from locate.application.interactors.register_user import RegisterUserInteractor
from locate.infrastructure.database import DATABASE_URL_VARIABLE, create_database_engine
from locate.infrastructure.postgres_user_repository import PostgresUserRepository
from locate.presentation.api.registration import registration_router
from locate.presentation.api.routes import router

_API_TITLE = "Locate API"


def create_app() -> FastAPI:
    database_url = os.getenv(DATABASE_URL_VARIABLE)
    engine = create_database_engine(database_url) if database_url else None

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if engine is not None:
                engine.dispose()

    registration = None
    if engine is not None:
        user_repository = PostgresUserRepository(sessionmaker(engine))
        hasher = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)
        registration = RegisterUserInteractor(user_repository, hasher.hash)

    app = FastAPI(title=_API_TITLE, version=__version__, lifespan=lifespan)
    app.include_router(router)
    app.include_router(registration_router(registration))
    return app
