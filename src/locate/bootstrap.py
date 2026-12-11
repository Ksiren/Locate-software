"""Сборка HTTP-приложения и его зависимостей."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from argon2 import PasswordHasher
from argon2.profiles import RFC_9106_LOW_MEMORY
from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

from locate import __version__
from locate.application.interactors.edit_claim import EditClaimInteractor
from locate.application.interactors.get_claim import GetClaimInteractor
from locate.application.interactors.issue_token import IssueTokenInteractor
from locate.application.interactors.item_catalog import (
    EditItemInteractor,
    ReadCatalogInteractor,
    RegisterItemInteractor,
)
from locate.application.interactors.list_claims import ListClaimsInteractor
from locate.application.interactors.register_user import RegisterUserInteractor
from locate.application.interactors.resolve_current_user import ResolveCurrentUserInteractor
from locate.application.interactors.review import (
    DecideClaimInteractor,
    IssueItemInteractor,
    ReviewClaimInteractor,
)
from locate.application.interactors.revoke_token import RevokeTokenInteractor
from locate.application.interactors.submit_claim import SubmitClaimInteractor
from locate.infrastructure.postgresql.connection import (
    DATABASE_URL_VARIABLE,
    create_database_engine,
)
from locate.infrastructure.postgresql.repositories.access_tokens import (
    PostgresAccessTokenRepository,
)
from locate.infrastructure.postgresql.repositories.claim_reader import PostgresClaimReader
from locate.infrastructure.postgresql.repositories.claims import PostgresClaimRepository
from locate.infrastructure.postgresql.repositories.items import PostgresItemRepository
from locate.infrastructure.postgresql.repositories.review_store import PostgresReviewStore
from locate.infrastructure.postgresql.repositories.users import PostgresUserRepository
from locate.infrastructure.security.password_verifier import PasswordVerifier
from locate.presentation.api.claim_details import claim_details_router
from locate.presentation.api.claim_edit import claim_edit_router
from locate.presentation.api.claim_list import claim_list_router
from locate.presentation.api.claim_submission import claim_submission_router
from locate.presentation.api.item_catalog import item_catalog_router
from locate.presentation.api.login import login_router
from locate.presentation.api.registration import registration_router
from locate.presentation.api.review_routes import create_review_router
from locate.presentation.api.routes import router
from locate.presentation.api.token_revocation import token_revocation_router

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
    issue_token = None
    resolve_current_user = None
    revoke_token = None
    submit_claim = None
    edit_claim = None
    get_claim = None
    list_claims = None
    items = None
    review_store = None
    if engine is not None:
        sessions = sessionmaker(engine)
        user_repository = PostgresUserRepository(sessions)
        tokens = PostgresAccessTokenRepository(sessions)
        hasher = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)
        registration = RegisterUserInteractor(user_repository, hasher.hash)
        verify_password = PasswordVerifier(hasher).matches
        issue_token = IssueTokenInteractor(user_repository, tokens, verify_password)
        resolve_current_user = ResolveCurrentUserInteractor(tokens, lambda: datetime.now(UTC))
        revoke_token = RevokeTokenInteractor(tokens)
        claim_repository = PostgresClaimRepository(sessions)
        submit_claim = SubmitClaimInteractor(claim_repository)
        edit_claim = EditClaimInteractor(claim_repository)
        claim_reader = PostgresClaimReader(sessions)
        get_claim = GetClaimInteractor(claim_reader)
        list_claims = ListClaimsInteractor(claim_reader)
        items = PostgresItemRepository(sessions)
        review_store = PostgresReviewStore(sessions)

    app = FastAPI(title=_API_TITLE, version=__version__, lifespan=lifespan)
    app.state.resolve_current_user = resolve_current_user
    app.include_router(router)
    app.include_router(registration_router(registration))
    app.include_router(login_router(issue_token))
    app.include_router(token_revocation_router(revoke_token))
    app.include_router(claim_submission_router(submit_claim))
    app.include_router(claim_edit_router(edit_claim))
    app.include_router(claim_details_router(get_claim))
    app.include_router(claim_list_router(list_claims))
    if items is not None:
        app.include_router(
            item_catalog_router(
                ReadCatalogInteractor(items),
                RegisterItemInteractor(items),
                EditItemInteractor(items),
            )
        )
    if review_store is not None:
        app.include_router(
            create_review_router(
                ReviewClaimInteractor(review_store),
                DecideClaimInteractor(review_store),
                IssueItemInteractor(review_store),
            )
        )
    return app
