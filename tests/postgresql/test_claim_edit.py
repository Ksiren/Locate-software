from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

_EDIT = {"applicant_details": " Анна, новый телефон ", "ownership_evidence": "На ремешке буква А"}


@pytest.fixture
def claim_id(registration_database: Engine, applicant: tuple) -> int:
    author_id, _ = applicant
    with registration_database.begin() as connection:
        return connection.execute(
            text(
                "WITH item AS (INSERT INTO items (public_description, hidden_features, "
                "found_place, found_at) VALUES ('Часы', 'Метка', 'Корпус', now()) RETURNING id) "
                "INSERT INTO claims (item_id, author_id, applicant_details, ownership_evidence) "
                "SELECT id, :author, 'Анна', 'Потёртый ремешок' FROM item RETURNING id"
            ),
            {"author": author_id},
        ).scalar_one()


def stored_claim(database: Engine, claim_id: int) -> dict:
    with database.connect() as connection:
        row = connection.execute(text("SELECT * FROM claims WHERE id = :id"), {"id": claim_id})
        return dict(row.mappings().one())


@pytest.mark.parametrize("fields", [["applicant_details"], ["ownership_evidence"], list(_EDIT)])
def test_author_edits_only_supplied_fields(
    identity_client: TestClient, registration_database: Engine, claim_id, applicant, fields
) -> None:
    _, headers = applicant
    before = stored_claim(registration_database, claim_id)
    changes = {field: _EDIT[field] for field in fields}
    url = f"/claims/{claim_id}"
    for _ in range(2):
        response = identity_client.patch(url, headers=headers, json=changes)
        assert response.status_code == 204 and response.content == b""
    assert stored_claim(registration_database, claim_id) == before | changes
    read_back = identity_client.get(url, headers=headers)
    assert read_back.status_code == 200
    for field, value in changes.items():
        assert read_back.json()[field] == value


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"status": "approved"},
        {"item_id": 2},
        {"author_id": 2},
        {"rejection_reason": "Отказ"},
        {"role": "applicant"},
        {"applicant_details": None},
        {"applicant_details": "  "},
        {"applicant_details": 12},
        {"ownership_evidence": "текст\0"},
    ],
)
def test_invalid_patch_is_rejected_as_a_whole(
    identity_client: TestClient, registration_database: Engine, claim_id, applicant, fields
) -> None:
    _, headers = applicant
    before = stored_claim(registration_database, claim_id)
    body = _EDIT | fields if fields else {}
    response = identity_client.patch(f"/claims/{claim_id}", headers=headers, json=body)
    assert response.status_code == 422 and _EDIT["ownership_evidence"] not in response.text
    assert stored_claim(registration_database, claim_id) == before


def test_other_users_cannot_edit(
    identity_client: TestClient, registration_database: Engine, claim_id: int, register_applicant
) -> None:
    other_id, headers = register_applicant("other")
    before = stored_claim(registration_database, claim_id)
    roles = {"applicant": 404, "registration_staff": 403, "responsible_staff": 403}
    for role, status in roles.items():
        with registration_database.begin() as connection:
            connection.execute(
                text("UPDATE users SET role = :role WHERE id = :id"), {"role": role, "id": other_id}
            )
        denied = identity_client.patch(f"/claims/{claim_id}", headers=headers, json=_EDIT)
        missing = identity_client.patch(f"/claims/{2**63 - 1}", headers=headers, json=_EDIT)
        assert denied.status_code == missing.status_code == status
        assert denied.json() == missing.json()
        assert before["ownership_evidence"] not in denied.text
        assert stored_claim(registration_database, claim_id) == before


def test_guest_and_invalid_tokens_cannot_edit(
    identity_client: TestClient, registration_database: Engine, claim_id: int, applicant: tuple
) -> None:
    author_id, headers = applicant
    before = stored_claim(registration_database, claim_id)
    with registration_database.begin() as connection:
        connection.execute(
            text(
                "UPDATE access_tokens SET issued_at = issued_at - interval '3 days', "
                "expires_at = expires_at - interval '3 days' WHERE user_id = :id"
            ),
            {"id": author_id},
        )
    for invalid in ({}, {"Authorization": "Bearer " + "x" * 43}, headers):
        response = identity_client.patch(f"/claims/{claim_id}", headers=invalid, json=_EDIT)
        assert response.status_code == 401 and response.headers["WWW-Authenticate"] == "Bearer"
        assert stored_claim(registration_database, claim_id) == before


@pytest.mark.parametrize(
    ("status", "reason", "commit"),
    [("approved", None, True), ("rejected", "Другая вещь", True), ("approved", None, False)],
)
def test_edit_checks_status_after_concurrent_decision(
    identity_client,
    registration_database,
    claim_id,
    applicant,
    wait_for_blocked_request,
    status,
    reason,
    commit,
) -> None:
    _, headers = applicant
    before = stored_claim(registration_database, claim_id)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with registration_database.connect() as writer:
            writer_pid = writer.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
            writer.execute(
                text(
                    "UPDATE claims SET status = :status, rejection_reason = :reason WHERE id = :id"
                ),
                {"id": claim_id, "status": status, "reason": reason},
            )
            future = pool.submit(
                identity_client.patch, f"/claims/{claim_id}", headers=headers, json=_EDIT
            )
            wait_for_blocked_request(writer_pid)
            if commit:
                writer.commit()
            else:
                writer.rollback()
        response = future.result(timeout=5)
    expected = {"status": status, "rejection_reason": reason} if commit else _EDIT
    assert response.status_code == (409 if commit else 204)
    assert stored_claim(registration_database, claim_id) == before | expected
