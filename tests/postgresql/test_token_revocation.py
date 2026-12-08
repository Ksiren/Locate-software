import hashlib
import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from locate.bootstrap import create_app

_REVOKE = "/auth/revoke"
_IDENTITY = "/test/identity"
_PASSWORD = "Тестовый пароль для входа"


def register(client: TestClient, login: str) -> int:
    response = client.post("/auth/register", json={"login": login, "password": _PASSWORD})
    assert response.status_code == 201
    return response.json()["id"]


def issue_token(client: TestClient, login: str) -> str:
    response = client.post("/auth/get_token", json={"login": login, "password": _PASSWORD})
    assert response.status_code == 200
    return response.json()["access_token"]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def stored_hashes(database: Engine) -> set[str]:
    with database.connect() as connection:
        return set(connection.exec_driver_sql("SELECT token_hash FROM access_tokens").scalars())


@pytest.fixture
def token(identity_client: TestClient) -> str:
    register(identity_client, "reader")
    return issue_token(identity_client, "reader")


def test_revoke_only_presented_token(
    identity_client: TestClient, registration_database: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    owner_id = register(identity_client, "reader")
    other_id = register(identity_client, "other")
    first = issue_token(identity_client, "reader")
    second = issue_token(identity_client, "reader")
    other = issue_token(identity_client, "other")

    assert identity_client.get(_IDENTITY, headers=bearer(first)).json()["id"] == owner_id
    for _ in range(2):
        response = identity_client.post(_REVOKE, headers=bearer(first))
        assert response.status_code == 204 and response.content == b""
        denied = identity_client.get(_IDENTITY, headers=bearer(first))
        assert denied.status_code == 401 and denied.headers["WWW-Authenticate"] == "Bearer"

    assert stored_hashes(registration_database) == {
        hashlib.sha256(value.encode("ascii")).hexdigest() for value in (second, other)
    }
    for valid_token, user_id in ((second, owner_id), (other, other_id)):
        identity = identity_client.get(_IDENTITY, headers=bearer(valid_token))
        assert identity.status_code == 200 and identity.json()["id"] == user_id
    assert first not in caplog.text


def test_revoke_unknown_and_expired(
    identity_client: TestClient, registration_database: Engine, token: str
) -> None:
    before = stored_hashes(registration_database)
    unknown = identity_client.post(_REVOKE, headers={"Authorization": "bEaReR  " + "A" * 43})
    assert unknown.status_code == 204 and unknown.content == b""
    assert stored_hashes(registration_database) == before
    with registration_database.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE access_tokens SET issued_at = now() - interval '49 hours', "
            "expires_at = now() - interval '1 hour'"
        )
    assert identity_client.get(_IDENTITY, headers=bearer(token)).status_code == 401
    expired = identity_client.post(_REVOKE, headers=bearer(token))
    assert expired.status_code == 204 and expired.content == b""
    assert not stored_hashes(registration_database)


def test_invalid_requests_preserve_token(
    identity_client: TestClient, registration_database: Engine, token: str
) -> None:
    before = stored_hashes(registration_database)
    duplicate = [("Authorization", f"Bearer {token}")] * 2
    invalid_separator = {"Authorization": f"Bearer \t{token}"}
    invalid_headers = (
        {},
        {"Authorization": "Basic abc"},
        bearer("bad"),
        invalid_separator,
        duplicate,
    )
    for headers in invalid_headers:
        denied = identity_client.post(_REVOKE, headers=headers)
        assert denied.status_code == 401 and denied.headers["WWW-Authenticate"] == "Bearer"
    for extra in ({"json": {"token": token}}, {"params": {"user_id": 1}}):
        response = identity_client.post(_REVOKE, headers=bearer(token), **extra)
        assert response.status_code == 422 and token not in response.text
    assert stored_hashes(registration_database) == before


def test_failed_commit_keeps_token(
    identity_client: TestClient,
    registration_database: Engine,
    token: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    with registration_database.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE retained_token (token_hash text REFERENCES access_tokens(token_hash) "
            "DEFERRABLE INITIALLY DEFERRED)"
        )
        connection.exec_driver_sql(
            "INSERT INTO retained_token SELECT token_hash FROM access_tokens"
        )
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        response = client.post(_REVOKE, headers=bearer(token))
    assert response.status_code == 500
    assert token not in response.text and token not in caplog.text
    assert identity_client.get(_IDENTITY, headers=bearer(token)).status_code == 200
