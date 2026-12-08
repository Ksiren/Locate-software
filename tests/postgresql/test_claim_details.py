from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

_DETAILS = "Анна, группа 247"
_EVIDENCE = "На браслете мои инициалы"
_HIDDEN = "Серийный номер под крышкой"
_FOUND_AT = "2026-11-01T10:00:00+00:00"


@pytest.fixture
def submitted_claim(
    identity_client: TestClient, registration_database: Engine, applicant: tuple
) -> tuple[int, int]:
    with registration_database.begin() as connection:
        item_id = connection.execute(
            text(
                "INSERT INTO items (public_description, hidden_features, found_place, found_at) "
                "VALUES ('Часы', :hidden, 'Корпус', :found_at) RETURNING id"
            ),
            {"hidden": _HIDDEN, "found_at": datetime.fromisoformat(_FOUND_AT)},
        ).scalar_one()
    _, headers = applicant
    response = identity_client.post(
        "/claims",
        headers=headers,
        json={"item_id": item_id, "applicant_details": _DETAILS, "ownership_evidence": _EVIDENCE},
    )
    assert response.status_code == 201
    return response.json()["id"], item_id


@pytest.mark.parametrize(
    ("status", "reason"),
    [("pending", None), ("approved", None), ("rejected", "Признаки различаются")],
)
def test_author_reads_claim_and_public_item(
    identity_client: TestClient,
    registration_database: Engine,
    applicant: tuple,
    submitted_claim: tuple,
    status: str,
    reason: str | None,
) -> None:
    claim_id, item_id = submitted_claim
    author_id, headers = applicant
    with registration_database.begin() as connection:
        connection.execute(
            text("UPDATE claims SET status = :status, rejection_reason = :reason WHERE id = :id"),
            {"id": claim_id, "status": status, "reason": reason},
        )
    response = identity_client.get(f"/claims/{claim_id}", headers=headers)
    assert response.status_code == 200 and _HIDDEN not in response.text
    claim = response.json()
    item = claim.pop("item")
    assert claim == {
        "id": claim_id,
        "item_id": item_id,
        "author_id": author_id,
        "applicant_details": _DETAILS,
        "ownership_evidence": _EVIDENCE,
        "status": status,
        "rejection_reason": reason,
    }
    assert datetime.fromisoformat(item.pop("found_at")) == datetime.fromisoformat(_FOUND_AT)
    assert item == {
        "id": item_id,
        "public_description": "Часы",
        "found_place": "Корпус",
        "status": "on_hold",
    }


def test_other_applicant_can_only_read_own_claim_on_same_item(
    identity_client: TestClient, applicant: tuple, register_applicant, submitted_claim: tuple
) -> None:
    owner_id, _ = applicant
    claim_id, item_id = submitted_claim
    _, headers = register_applicant("other")
    created = identity_client.post(
        "/claims",
        headers=headers,
        json={"item_id": item_id, "applicant_details": "Пётр", "ownership_evidence": "Потёртость"},
    )
    assert created.status_code == 201
    own = identity_client.get(f"/claims/{created.json()['id']}", headers=headers)
    assert own.status_code == 200 and own.json()["applicant_details"] == "Пётр"
    params = {"author_id": owner_id, "role": "responsible_staff"}
    foreign = identity_client.get(f"/claims/{claim_id}", headers=headers, params=params)
    missing = identity_client.get(f"/claims/{2**63 - 1}", headers=headers)
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json() == {"detail": "Заявка не найдена"}


def test_staff_access_uses_current_database_role(
    identity_client: TestClient,
    registration_database: Engine,
    applicant: tuple,
    register_applicant,
    submitted_claim: tuple,
) -> None:
    claim_id, _ = submitted_claim
    url = f"/claims/{claim_id}"
    staff_id, headers = register_applicant("employee")
    _, author_headers = applicant
    author_response = identity_client.get(url, headers=author_headers)
    assert author_response.status_code == 200

    def set_role(role: str) -> None:
        with registration_database.begin() as connection:
            connection.execute(
                text("UPDATE users SET role = :role WHERE id = :id"), {"id": staff_id, "role": role}
            )

    set_role("responsible_staff")
    response = identity_client.get(url, headers=headers)
    assert response.status_code == 200 and response.json() == author_response.json()

    set_role("registration_staff")
    denied = identity_client.get(url, headers=headers)
    missing = identity_client.get(f"/claims/{2**63 - 1}", headers=headers)
    assert denied.status_code == missing.status_code == 403
    assert denied.json() == missing.json()
    assert all(value not in denied.text for value in (_DETAILS, _EVIDENCE, _HIDDEN))


def test_claim_requires_a_valid_token(
    identity_client: TestClient,
    registration_database: Engine,
    applicant: tuple,
    submitted_claim: tuple,
) -> None:
    claim_id, _ = submitted_claim
    author_id, headers = applicant
    with registration_database.begin() as connection:
        connection.execute(
            text(
                "UPDATE access_tokens SET issued_at = issued_at - interval '3 days', "
                "expires_at = expires_at - interval '3 days' WHERE user_id = :id"
            ),
            {"id": author_id},
        )
    for invalid_headers in ({}, {"Authorization": "Bearer " + "x" * 43}, headers):
        response = identity_client.get(f"/claims/{claim_id}", headers=invalid_headers)
        assert response.status_code == 401 and response.headers["WWW-Authenticate"] == "Bearer"
        assert all(value not in response.text for value in (_DETAILS, _EVIDENCE, _HIDDEN))


@pytest.mark.parametrize("claim_id", ["abc", 0, 2**63])
def test_invalid_claim_id(identity_client: TestClient, applicant: tuple, claim_id) -> None:
    _, headers = applicant
    assert identity_client.get(f"/claims/{claim_id}", headers=headers).status_code == 422
