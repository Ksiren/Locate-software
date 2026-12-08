import os
from collections.abc import Callable, Iterator
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text
from sqlalchemy.schema import CreateSchema, DropSchema

from locate.bootstrap import create_app
from locate.domain.user import AuthenticatedUser
from locate.infrastructure.postgresql.connection import (
    DATABASE_URL_VARIABLE,
    create_database_engine,
)
from locate.presentation.api.current_user import CurrentUser

_PROJECT_CONFIG = Path(__file__).resolve().parents[2] / "pyproject.toml"
_TEST_DATABASE_URL = "LOCATE_TEST_DATABASE_URL"


@pytest.fixture
def test_engine() -> Iterator[Engine]:
    url = os.environ.get(_TEST_DATABASE_URL)
    if not url:
        pytest.skip(f"Для тестов PostgreSQL укажи {_TEST_DATABASE_URL}")
    engine = create_database_engine(url)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def connection(test_engine: Engine) -> Iterator[Connection]:
    with test_engine.connect() as connection:
        schema = f"locate_test_{uuid4().hex}"
        connection.execute(CreateSchema(schema))
        connection.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
        yield connection


@pytest.fixture
def registration_database(test_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    schema = f"locate_test_{uuid4().hex}"
    with test_engine.begin() as connection:
        connection.execute(CreateSchema(schema))
    try:
        url = test_engine.url.update_query_dict({"options": f"-csearch_path={schema}"})
        monkeypatch.setenv(DATABASE_URL_VARIABLE, url.render_as_string(hide_password=False))
        command.upgrade(Config(toml_file=_PROJECT_CONFIG), "head")
        engine = create_database_engine()
        try:
            yield engine
        finally:
            engine.dispose()
    finally:
        with test_engine.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))


@pytest.fixture
def identity_client(registration_database: Engine) -> Iterator[TestClient]:
    app = create_app()

    @app.get("/test/identity")
    def identity(current_user: CurrentUser) -> AuthenticatedUser:
        return current_user

    with TestClient(app) as client:
        yield client


@pytest.fixture
def register_applicant(identity_client: TestClient) -> Callable[[str], tuple[int, dict[str, str]]]:
    def register(login: str) -> tuple[int, dict[str, str]]:
        credentials = {"login": login, "password": "Тестовый пароль заявителя"}
        registration = identity_client.post("/auth/register", json=credentials)
        assert registration.status_code == 201
        grant = identity_client.post("/auth/get_token", json=credentials)
        assert grant.status_code == 200
        token = grant.json()["access_token"]
        return registration.json()["id"], {"Authorization": f"Bearer {token}"}

    return register


@pytest.fixture
def applicant(register_applicant) -> tuple[int, dict[str, str]]:
    return register_applicant("reader")


@pytest.fixture
def wait_for_blocked_request(registration_database: Engine) -> Callable[[int], None]:
    waiting = text(
        "SELECT EXISTS (SELECT 1 FROM pg_locks WHERE NOT granted "
        "AND :writer_pid = ANY(pg_blocking_pids(pid)))"
    )

    def wait(writer_pid: int) -> None:
        deadline = monotonic() + 5
        with registration_database.connect() as observer:
            while monotonic() < deadline:
                if observer.scalar(waiting, {"writer_pid": writer_pid}):
                    return
                sleep(0.01)
        pytest.fail("Запрос не дождался блокировки строки")

    return wait


@pytest.fixture
def migration_config(connection: Connection) -> Config:
    config = Config(toml_file=_PROJECT_CONFIG)
    config.attributes["connection"] = connection
    return config


@pytest.fixture
def populated_database(connection: Connection, migration_config: Config) -> Connection:
    command.upgrade(migration_config, "head")
    connection.exec_driver_sql(
        "INSERT INTO users (login, password_hash) VALUES ('reader', 'test-hash')"
    )
    connection.exec_driver_sql(
        "INSERT INTO users (login, password_hash, role) "
        "VALUES ('reviewer', 'test-hash', 'responsible_staff'), "
        "('second-reader', 'test-hash', 'applicant')"
    )
    connection.exec_driver_sql(
        "INSERT INTO access_tokens (token_hash, user_id, issued_at, expires_at) "
        "SELECT repeat(digit, 64), 1, now(), now() + interval '48 hours' "
        "FROM (VALUES ('a'), ('b')) AS tokens(digit)"
    )
    connection.exec_driver_sql(
        "INSERT INTO items (public_description, hidden_features, found_place, found_at) "
        "VALUES ('Часы', 'Гравировка', 'Библиотека', now())"
    )
    connection.exec_driver_sql(
        "INSERT INTO claims (item_id, author_id, applicant_details, ownership_evidence, status) "
        "VALUES (1, 1, 'Заявитель', 'Описание', 'approved'), "
        "(1, 3, 'Другой заявитель', 'Другое описание', 'approved')"
    )
    connection.exec_driver_sql(
        "INSERT INTO issuances (item_id, claim_id, recipient_id, issued_by_id, issued_at) "
        "VALUES (1, 1, 1, 2, now())"
    )
    connection.exec_driver_sql("UPDATE items SET status = 'issued' WHERE id = 1")
    return connection
