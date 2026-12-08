import hashlib
import logging
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import sessionmaker

from locate.application.interactors.resolve_current_user import ResolveCurrentUserInteractor
from locate.domain.user import UserRole
from locate.infrastructure.postgresql.repositories.access_tokens import (
    PostgresAccessTokenRepository,
)

_LOGIN = "/auth/get_token"
_PROTECTED = "/test/identity"
_CREDENTIALS = {"login": "reader", "password": " Пароль читателя "}


@pytest.fixture
def client(identity_client: TestClient) -> TestClient:
    assert identity_client.post("/auth/register", json=_CREDENTIALS).status_code == 201
    return identity_client


@pytest.mark.parametrize("role", list(UserRole))
def test_login_and_current_user(
    client: TestClient,
    registration_database: Engine,
    role: UserRole,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    with registration_database.begin() as connection:
        user_id = connection.execute(
            text("UPDATE users SET role = :role RETURNING id"), {"role": role.value}
        ).scalar_one()
    response = client.post(_LOGIN, json=_CREDENTIALS)
    assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
    grant = response.json()
    assert set(grant) == {"access_token", "expires_at"}
    token = grant["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    identity = client.get(_PROTECTED, headers=headers, params={"user_id": 999, "role": "guest"})
    assert identity.status_code == 200 and identity.json() == {"id": user_id, "role": role.value}
    with registration_database.connect() as connection:
        saved = connection.exec_driver_sql("SELECT * FROM access_tokens").one()
    assert saved.user_id == user_id
    assert saved.token_hash == hashlib.sha256(token.encode("ascii")).hexdigest()
    expires_at = datetime.fromisoformat(grant["expires_at"])
    assert saved.expires_at == expires_at and expires_at.utcoffset() == timedelta(0)
    assert saved.expires_at - saved.issued_at == timedelta(hours=48)
    assert token not in caplog.text and _CREDENTIALS["password"] not in caplog.text


def test_current_user_reads_changed_role(client: TestClient, registration_database: Engine) -> None:
    token = client.post(_LOGIN, json=_CREDENTIALS).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get(_PROTECTED, headers=headers).json()["role"] == "applicant"
    with registration_database.begin() as connection:
        connection.exec_driver_sql("UPDATE users SET role = 'responsible_staff'")
    valid = client.get(_PROTECTED, headers=headers)
    assert valid.status_code == 200 and valid.json()["role"] == "responsible_staff"


def test_expiry_boundary(client: TestClient, registration_database: Engine) -> None:
    grant = client.post(_LOGIN, json=_CREDENTIALS).json()
    expiry = datetime.fromisoformat(grant["expires_at"])
    headers = {"Authorization": f"Bearer {grant['access_token']}"}
    repository = PostgresAccessTokenRepository(sessionmaker(registration_database))
    for offset, expected in ((-1, 200), (0, 401), (1, 401)):
        now = expiry + timedelta(seconds=offset)
        resolver = ResolveCurrentUserInteractor(repository, lambda: now)
        client.app.state.resolve_current_user = resolver
        assert client.get(_PROTECTED, headers=headers).status_code == expected


def test_failed_login_creates_no_token(client: TestClient, registration_database: Engine) -> None:
    unknown = client.post(_LOGIN, json=_CREDENTIALS | {"login": "absent"})
    wrong = client.post(_LOGIN, json=_CREDENTIALS | {"password": "wrong"})
    assert wrong.status_code == unknown.status_code == 401 and wrong.json() == unknown.json()
    assert client.post(_LOGIN, json=_CREDENTIALS | {"role": "responsible_staff"}).status_code == 422
    assert client.post(_LOGIN, data=_CREDENTIALS).status_code == 415
    assert client.post(_LOGIN, params={"login": "reader"}, json=_CREDENTIALS).status_code == 422
    with registration_database.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM access_tokens").scalar_one() == 0


@pytest.mark.parametrize("header", ["", "Basic abc", "Bearer", "Bearer bad", "Bearer " + "x" * 43])
def test_invalid_bearer_returns_challenge(client: TestClient, header: str) -> None:
    headers = {"Authorization": header} if header else {}
    response = client.get(_PROTECTED, headers=headers)
    assert response.status_code == 401 and response.headers["WWW-Authenticate"] == "Bearer"
