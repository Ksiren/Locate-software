from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from locate.domain.user import UserRole

_CLAIMS = "/claims"
_PASSWORD = "Тестовый пароль заявителя"
_DETAILS = " Анна, группа 247 "
_EVIDENCE = "На ремешке мои инициалы"
_HIDDEN = "Серийный номер под крышкой"


def register_applicant(client: TestClient, login: str) -> tuple[int, dict[str, str]]:
    credentials = {"login": login, "password": _PASSWORD}
    registration = client.post("/auth/register", json=credentials)
    assert registration.status_code == 201
    grant = client.post("/auth/get_token", json=credentials)
    assert grant.status_code == 200
    return registration.json()["id"], {"Authorization": f"Bearer {grant.json()['access_token']}"}


@pytest.fixture
def applicant(identity_client: TestClient) -> tuple[int, dict[str, str]]:
    return register_applicant(identity_client, "reader")


@pytest.fixture
def submission(registration_database: Engine) -> dict:
    with registration_database.begin() as connection:
        item_id = connection.execute(
            text(
                "INSERT INTO items (public_description, hidden_features, found_place, found_at) "
                "VALUES ('Часы', :hidden, 'Корпус', now()) RETURNING id"
            ),
            {"hidden": _HIDDEN},
        ).scalar_one()
    return {"item_id": item_id, "applicant_details": _DETAILS, "ownership_evidence": _EVIDENCE}


def claim_count(database: Engine) -> int:
    with database.connect() as connection:
        return connection.exec_driver_sql("SELECT count(*) FROM claims").scalar_one()


def test_applicants_submit_pending_claims_for_one_item(
    identity_client: TestClient, registration_database: Engine, submission: dict
) -> None:
    expected = []
    for login in ("reader", "other"):
        user_id, headers = register_applicant(identity_client, login)
        response = identity_client.post(_CLAIMS, headers=headers, json=submission)
        assert response.status_code == 201
        claim_id = response.json()["id"]
        assert response.json() == {"id": claim_id, "status": "pending"}
        expected.append(
            (claim_id, submission["item_id"], user_id, _DETAILS, _EVIDENCE, "pending", None)
        )
    with registration_database.connect() as connection:
        rows = connection.exec_driver_sql(
            "SELECT id, item_id, author_id, applicant_details, ownership_evidence, status, "
            "rejection_reason FROM claims ORDER BY id"
        ).all()
        assert rows == expected
        assert connection.exec_driver_sql("SELECT status FROM items").scalar_one() == "on_hold"


def test_guests_and_staff_cannot_submit(
    identity_client: TestClient, registration_database: Engine, applicant: tuple, submission: dict
) -> None:
    user_id, headers = applicant
    for unauthorized in ({}, {"Authorization": "Bearer " + "x" * 43}):
        response = identity_client.post(_CLAIMS, headers=unauthorized, json=submission)
        assert response.status_code == 401 and response.headers["WWW-Authenticate"] == "Bearer"
    for role in (UserRole.REGISTRATION_STAFF, UserRole.RESPONSIBLE_STAFF):
        with registration_database.begin() as connection:
            connection.execute(
                text("UPDATE users SET role = :role WHERE id = :id"), {"role": role, "id": user_id}
            )
        response = identity_client.post(_CLAIMS, headers=headers, json=submission)
        assert response.status_code == 403
    assert claim_count(registration_database) == 0


def test_missing_or_issued_item(
    identity_client: TestClient, registration_database: Engine, applicant: tuple, submission: dict
) -> None:
    _, headers = applicant
    missing = submission | {"item_id": submission["item_id"] + 1}
    assert identity_client.post(_CLAIMS, headers=headers, json=missing).status_code == 404
    with registration_database.begin() as connection:
        connection.exec_driver_sql("UPDATE items SET status = 'issued'")
    conflict = identity_client.post(_CLAIMS, headers=headers, json=submission)
    assert conflict.status_code == 409 and _HIDDEN not in conflict.text
    assert claim_count(registration_database) == 0


@pytest.mark.parametrize(
    "fields",
    [
        {"author_id": 999},
        {"role": "applicant"},
        {"status": "approved"},
        {"rejection_reason": "Отказ"},
        {"applicant_details": "  "},
        {"ownership_evidence": ""},
        {"ownership_evidence": "текст\0"},
        {"item_id": True},
        {"item_id": 2**63},
    ],
)
def test_invalid_fields_do_not_create_claim(
    identity_client: TestClient,
    registration_database: Engine,
    applicant: tuple,
    submission: dict,
    fields: dict,
) -> None:
    _, headers = applicant
    response = identity_client.post(_CLAIMS, headers=headers, json=submission | fields)
    assert response.status_code == 422
    assert _DETAILS not in response.text and _EVIDENCE not in response.text
    assert claim_count(registration_database) == 0


def wait_for_item_lock(database: Engine, writer_pid: int) -> None:
    waiting = text(
        "SELECT EXISTS (SELECT 1 FROM pg_locks WHERE NOT granted "
        "AND :writer_pid = ANY(pg_blocking_pids(pid)))"
    )
    deadline = monotonic() + 5
    with database.connect() as observer:
        while monotonic() < deadline:
            if observer.scalar(waiting, {"writer_pid": writer_pid}):
                return
            sleep(0.01)
    pytest.fail("Подача заявки не дождалась блокировки вещи")


@pytest.mark.parametrize("commit_issuance", [True, False])
def test_submit_waits_for_item_status_change(
    identity_client: TestClient,
    registration_database: Engine,
    applicant: tuple,
    submission: dict,
    commit_issuance: bool,
) -> None:
    _, headers = applicant
    with ThreadPoolExecutor(max_workers=1) as pool:
        with registration_database.connect() as writer:
            writer_pid = writer.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
            writer.execute(
                text("UPDATE items SET status = 'issued' WHERE id = :id"),
                {"id": submission["item_id"]},
            )
            future = pool.submit(identity_client.post, _CLAIMS, headers=headers, json=submission)
            wait_for_item_lock(registration_database, writer_pid)
            if commit_issuance:
                writer.commit()
            else:
                writer.rollback()
        response = future.result(timeout=5)
    assert response.status_code == (409 if commit_issuance else 201)
    assert claim_count(registration_database) == (0 if commit_issuance else 1)
