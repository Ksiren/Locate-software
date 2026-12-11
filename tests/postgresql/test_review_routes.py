"""HTTP-сценарии M3 с настоящей схемой PostgreSQL."""

from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from argon2 import PasswordHasher
from argon2.profiles import RFC_9106_LOW_MEMORY
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError
from starlette.types import Message, Receive, Scope, Send

from locate.bootstrap import create_app
from locate.domain.access_token import hash_token

_TOKENS = {"applicant": "a" * 43, "staff": "b" * 43, "desk": "c" * 43}
_STAFF = {"Authorization": f"Bearer {_TOKENS['staff']}"}
_ISSUE = "/items/1/issuances"
_PASSWORD = "test-only password for responsible staff"


@pytest.fixture
def review_database(registration_database: Engine) -> Engine:
    with registration_database.begin() as connection:
        statements = [
            "INSERT INTO users (login, password_hash, role) VALUES "
            "('alice','fixture','applicant'), ('bob','fixture','applicant'), "
            "('staff','fixture','responsible_staff'), "
            "('desk','fixture','registration_staff')",
            "INSERT INTO items (public_description, hidden_features, found_place, found_at) "
            "VALUES ('часы','гравировка','библиотека',now()), "
            "('книга','надпись','парк',now())",
            "INSERT INTO claims "
            "(item_id, author_id, applicant_details, ownership_evidence, status,"
            " rejection_reason) VALUES "
            "(1,1,'Заявитель A','Описание A','pending',NULL), "
            "(1,1,'Заявитель A','Описание A','approved',NULL), "
            "(1,2,'Заявитель B','Описание B','approved',NULL), "
            "(2,2,'Заявитель B','Описание B','approved',NULL), "
            "(1,2,'Заявитель B','Описание B','rejected','Данные не совпали')",
        ]
        for statement in statements:
            connection.execute(text(statement))
        password_hash = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY).hash(_PASSWORD)
        connection.execute(
            text("UPDATE users SET password_hash = :digest WHERE id = 3"),
            {"digest": password_hash},
        )
        for name, user_id in (("applicant", 1), ("staff", 3), ("desk", 4)):
            connection.execute(
                text(
                    "INSERT INTO access_tokens (token_hash, user_id, issued_at, expires_at) "
                    "VALUES (:digest, :user_id, now(), now() + interval '48 hours')"
                ),
                {"digest": hash_token(_TOKENS[name]), "user_id": user_id},
            )
    return registration_database


@pytest.fixture
def make_client(review_database: Engine) -> Callable[..., TestClient]:
    def build(*, lose_response: bool = False, propagate_error: bool = False) -> TestClient:
        app = create_app()
        if not lose_response:
            return TestClient(app, raise_server_exceptions=propagate_error)

        async def disconnect_after_commit(scope: Scope, receive: Receive, send: Send) -> None:
            async def send_or_disconnect(message: Message) -> None:
                if message["type"] == "http.response.start" and message["status"] == 201:
                    raise ConnectionError("тестовая потеря ответа после commit")
                await send(message)

            await app(scope, receive, send_or_disconnect)

        return TestClient(disconnect_after_commit)

    return build


@pytest.fixture
def client(make_client: Callable[[], TestClient]) -> Iterator[TestClient]:
    with make_client() as instance:
        yield instance


def db_state(engine: Engine) -> tuple[str, list[tuple[int, int, int]]]:
    with engine.connect() as connection:
        status = connection.execute(text("SELECT status FROM items WHERE id = 1")).scalar_one()
        records = (
            connection.execute(
                text("SELECT claim_id, recipient_id, issued_by_id FROM issuances WHERE item_id = 1")
            )
            .tuples()
            .all()
        )
        return status, records


def test_review_returns_hidden_features_to_responsible_staff(client: TestClient) -> None:
    response = client.get("/claims/1/review", headers=_STAFF)
    assert response.status_code == 200
    assert response.json()["hidden_features"] == "гравировка"
    assert response.json()["ownership_evidence"] == "Описание A"
    assert client.get("/claims/999/review", headers=_STAFF).status_code == 404


@pytest.mark.parametrize("token,status", [(None, 401), ("applicant", 403), ("desk", 403)])
def test_role_restricts_all_three_routes(
    client: TestClient, review_database: Engine, token: str | None, status: int
) -> None:
    headers = {"Authorization": f"Bearer {_TOKENS[token]}"} if token else {}
    assert client.get("/claims/1/review", headers=headers).status_code == status
    assert (
        client.post(
            "/claims/1/decision", json={"decision": "approved"}, headers=headers
        ).status_code
        == status
    )
    assert client.post(_ISSUE, json={"claim_id": 2}, headers=headers).status_code == status
    assert db_state(review_database) == ("on_hold", [])
    assert client.get("/claims/1/review", headers=_STAFF).json()["status"] == "pending"


def test_approval_does_not_issue_and_decision_is_final(
    client: TestClient, review_database: Engine
) -> None:
    endpoint = "/claims/1/decision"
    response = client.post(endpoint, json={"decision": "approved"}, headers=_STAFF)
    assert response.status_code == 200
    assert response.json() == {"id": 1, "status": "approved", "rejection_reason": None}
    assert db_state(review_database) == ("on_hold", [])
    assert (
        client.post(
            endpoint,
            json={"decision": "rejected", "rejection_reason": "не совпало"},
            headers=_STAFF,
        ).status_code
        == 409
    )
    assert client.get("/claims/1/review", headers=_STAFF).json()["status"] == "approved"


def test_rejection_needs_reason(client: TestClient) -> None:
    endpoint = "/claims/1/decision"
    for reason in (None, "", " \t "):
        assert (
            client.post(
                endpoint, json={"decision": "rejected", "rejection_reason": reason}, headers=_STAFF
            ).status_code
            == 422
        )
    response = client.post(
        endpoint, json={"decision": "rejected", "rejection_reason": "Не совпало"}, headers=_STAFF
    )
    assert response.status_code == 200
    assert response.json()["rejection_reason"] == "Не совпало"


@pytest.mark.parametrize("claim_id,status", [(999, 404), (1, 409), (4, 409), (5, 409)])
def test_invalid_basis_leaves_database_unchanged(
    client: TestClient, review_database: Engine, claim_id: int, status: int
) -> None:
    assert client.post(_ISSUE, json={"claim_id": claim_id}, headers=_STAFF).status_code == status
    assert db_state(review_database) == ("on_hold", [])


def test_issuance_uses_saved_recipient_and_survives_retry(
    client: TestClient, review_database: Engine, make_client: Callable[[], TestClient]
) -> None:
    rejected = client.post(_ISSUE, json={"claim_id": 2, "recipient_id": 2}, headers=_STAFF)
    assert rejected.status_code == 422
    assert db_state(review_database) == ("on_hold", [])
    success = client.post(_ISSUE, json={"claim_id": 2}, headers=_STAFF)
    assert success.status_code == 201
    assert success.json()["recipient_id"] == 1
    assert success.json()["issued_by_id"] == 3
    # Второй экземпляр приложения не использует состояние первого.
    review_database.dispose()
    with make_client() as restarted:
        assert restarted.post(_ISSUE, json={"claim_id": 3}, headers=_STAFF).status_code == 409
    assert db_state(review_database) == ("issued", [(2, 1, 3)])


@pytest.mark.parametrize("claims", [(2, 3), (2, 2)])
def test_parallel_requests_result_in_one_issuance(
    make_client: Callable[[], TestClient], review_database: Engine, claims: tuple[int, int]
) -> None:
    ready = Barrier(2)

    def send(client: TestClient, claim_id: int, headers: dict[str, str]) -> tuple[int, int]:
        ready.wait(timeout=15)
        response = client.post(_ISSUE, json={"claim_id": claim_id}, headers=headers)
        return claim_id, response.status_code

    # Синхронизируем запросы, а не создание двух приложений.
    with make_client() as first, make_client() as second, ThreadPoolExecutor(max_workers=2) as pool:
        first_headers = staff_login(first)
        second_headers = staff_login(second)
        left = pool.submit(send, first, claims[0], first_headers)
        right = pool.submit(send, second, claims[1], second_headers)
        outcomes = [left.result(), right.result()]
    assert sorted(status for _, status in outcomes) == [201, 409]
    winner = next(claim_id for claim_id, status in outcomes if status == 201)
    assert db_state(review_database) == ("issued", [(winner, winner - 1, 3)])


def test_database_failure_after_insert_rolls_back_both_changes(
    client: TestClient, review_database: Engine
) -> None:
    with review_database.begin() as connection:
        connection.execute(
            text("""
            CREATE FUNCTION fail_item_update() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'synthetic test failure';
            END
            $$;
        """)
        )
        connection.execute(
            text("""
            CREATE TRIGGER fail_item_update BEFORE UPDATE ON items
            FOR EACH ROW EXECUTE FUNCTION fail_item_update()
        """)
        )
    assert client.post(_ISSUE, json={"claim_id": 2}, headers=_STAFF).status_code == 500
    assert db_state(review_database) == ("on_hold", [])
    with review_database.begin() as connection:
        connection.execute(text("DROP TRIGGER fail_item_update ON items"))
    assert client.post(_ISSUE, json={"claim_id": 2}, headers=_STAFF).status_code == 201
    assert db_state(review_database) == ("issued", [(2, 1, 3)])


def test_deferred_failure_at_commit_rolls_back_both_changes(
    client: TestClient, make_client: Callable[..., TestClient], review_database: Engine
) -> None:
    with review_database.begin() as connection:
        connection.execute(
            text("""
            CREATE FUNCTION fail_issuance_commit() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF NEW.status <> 'issued' OR NOT EXISTS
                    (SELECT 1 FROM issuances WHERE item_id = NEW.id)
                THEN
                    RAISE EXCEPTION 'fixture did not observe both changes';
                END IF;
                RAISE EXCEPTION 'synthetic failure while committing both changes';
            END
            $$;
        """)
        )
        connection.execute(
            text("""
            CREATE CONSTRAINT TRIGGER fail_issuance_commit
            AFTER UPDATE ON items DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION fail_issuance_commit()
        """)
        )
    with (
        make_client(propagate_error=True) as strict_client,
        pytest.raises(DBAPIError, match="synthetic failure while committing both changes"),
    ):
        strict_client.post(_ISSUE, json={"claim_id": 2}, headers=_STAFF)
    assert db_state(review_database) == ("on_hold", [])
    with review_database.begin() as connection:
        connection.execute(text("DROP TRIGGER fail_issuance_commit ON items"))
    assert client.post(_ISSUE, json={"claim_id": 2}, headers=_STAFF).status_code == 201
    assert db_state(review_database) == ("issued", [(2, 1, 3)])


def test_lost_response_after_commit_does_not_allow_a_second_issuance(
    client: TestClient, make_client: Callable[..., TestClient], review_database: Engine
) -> None:
    with (
        make_client(lose_response=True) as disconnected,
        pytest.raises(ConnectionError, match="тестовая потеря ответа после commit"),
    ):
        disconnected.post(_ISSUE, json={"claim_id": 2}, headers=_STAFF)
    assert db_state(review_database) == ("issued", [(2, 1, 3)])
    assert client.post(_ISSUE, json={"claim_id": 2}, headers=_STAFF).status_code == 409
    assert db_state(review_database) == ("issued", [(2, 1, 3)])


def staff_login(client: TestClient) -> dict[str, str]:
    login = client.post("/auth/get_token", json={"login": "staff", "password": _PASSWORD})
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_staff_password_login_can_issue(client: TestClient, review_database: Engine) -> None:
    headers = staff_login(client)
    assert client.get("/claims/2/review", headers=headers).status_code == 200
    response = client.post(_ISSUE, json={"claim_id": 2}, headers=headers)
    assert response.status_code == 201
    assert db_state(review_database) == ("issued", [(2, 1, 3)])


def test_author_edit_and_staff_decision_keep_consistent_claim(
    make_client: Callable[[], TestClient], review_database: Engine
) -> None:
    ready = Barrier(2)

    def edit(client: TestClient) -> int:
        ready.wait(timeout=15)
        return client.patch(
            "/claims/1",
            json={"ownership_evidence": "Уточнённое описание"},
            headers={"Authorization": f"Bearer {_TOKENS['applicant']}"},
        ).status_code

    def approve(client: TestClient) -> int:
        ready.wait(timeout=15)
        return client.post(
            "/claims/1/decision", json={"decision": "approved"}, headers=_STAFF
        ).status_code

    with make_client() as author, make_client() as staff, ThreadPoolExecutor(max_workers=2) as pool:
        edit_result, decision_result = pool.submit(edit, author), pool.submit(approve, staff)
        edited, decided = edit_result.result(), decision_result.result()
    assert decided == 200
    assert edited in (204, 409)
    with review_database.connect() as connection:
        actual = connection.execute(
            text("SELECT status, ownership_evidence FROM claims WHERE id = 1")
        ).one()
    assert actual == ("approved", "Уточнённое описание" if edited == 204 else "Описание A")
