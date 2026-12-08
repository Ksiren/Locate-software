import logging
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus
from threading import Barrier

import pytest
from argon2 import PasswordHasher, Type, extract_parameters
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from locate.bootstrap import create_app

_PATH = "/auth/register"
_LOGIN = "reader"
_PASSWORD = "  Пароль для теста  "


@pytest.fixture
def client(registration_database: Engine) -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client


def test_registration_persists_applicants_with_independent_salts(
    client: TestClient, registration_database: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    hashes = []
    for login in ("A.1", "b" * 64):
        response = client.post(_PATH, json={"login": login, "password": _PASSWORD})
        assert response.status_code == HTTPStatus.CREATED
        with registration_database.connect() as connection:
            row = connection.execute(
                text("SELECT id, role, password_hash FROM users WHERE login = :login"),
                {"login": login},
            ).one()
            token_count = connection.exec_driver_sql("SELECT count(*) FROM access_tokens")
            assert token_count.scalar_one() == 0
        assert response.json() == {"id": row.id}
        assert row.role == "applicant"
        assert extract_parameters(row.password_hash).type == Type.ID
        assert PasswordHasher().verify(row.password_hash, _PASSWORD)
        hashes.append(row.password_hash)
    assert hashes[0] != hashes[1]
    assert _PASSWORD not in caplog.text


def test_duplicate_registration_preserves_existing_staff_account(
    client: TestClient, registration_database: Engine
) -> None:
    original_hash = PasswordHasher().hash("Original staff password")
    with registration_database.begin() as connection:
        connection.execute(
            text("INSERT INTO users (login, password_hash, role) VALUES (:login, :hash, :role)"),
            {"login": _LOGIN, "hash": original_hash, "role": "responsible_staff"},
        )
    response = client.post(_PATH, json={"login": _LOGIN, "password": _PASSWORD})
    assert response.status_code == HTTPStatus.CONFLICT
    with registration_database.connect() as connection:
        assert connection.exec_driver_sql("SELECT login, password_hash, role FROM users").one() == (
            _LOGIN,
            original_hash,
            "responsible_staff",
        )


def test_concurrent_registrations_create_one_account(
    client: TestClient, registration_database: Engine
) -> None:
    start = Barrier(2)

    def register(password: str) -> int:
        start.wait(timeout=10)
        return client.post(_PATH, json={"login": _LOGIN, "password": password}).status_code

    passwords = ("a" * 15, "b" * 128)
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(register, passwords))
    assert sorted(statuses) == [HTTPStatus.CREATED, HTTPStatus.CONFLICT]
    with registration_database.connect() as connection:
        saved_hash = connection.exec_driver_sql("SELECT password_hash FROM users").scalar_one()
    assert PasswordHasher().verify(saved_hash, passwords[statuses.index(HTTPStatus.CREATED)])


@pytest.mark.parametrize(
    "fields",
    [
        {"role": "responsible_staff"},
        {"user_id": 42},
        {"login": "ab"},
        {"login": "a" * 65},
        {"login": "bad login"},
        {"password": "short"},
        {"password": "p" * 129},
        {"password": " " * 15},
    ],
)
def test_invalid_fields_are_rejected_without_writing_or_echoing_input(
    client: TestClient,
    registration_database: Engine,
    fields: dict,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    body = {"login": _LOGIN, "password": _PASSWORD} | fields
    response = client.post(_PATH, json=body)
    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert body["password"] not in response.text
    assert body["password"] not in caplog.text
    with registration_database.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM users").scalar_one() == 0


def test_credentials_are_accepted_only_in_json(client: TestClient) -> None:
    credentials = {"login": _LOGIN, "password": _PASSWORD}
    assert client.post(_PATH, data=credentials).status_code == HTTPStatus.UNSUPPORTED_MEDIA_TYPE
    response = client.post(_PATH, json=credentials, params={"user_id": 1})
    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    missing_login = client.post(_PATH, json={"password": _PASSWORD})
    assert missing_login.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert _PASSWORD not in missing_login.text


@pytest.mark.parametrize("suffix", ['"', r'\ud800"}'])
def test_invalid_json_or_unicode_does_not_echo_password(client: TestClient, suffix: str) -> None:
    body = '{"login":"reader","password":"sensitive test value' + suffix
    response = client.post(_PATH, content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert "sensitive test value" not in response.text
