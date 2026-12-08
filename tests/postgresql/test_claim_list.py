import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

_CLAIMS = "/claims"
_HIDDEN = "Гравировка под крышкой"


@pytest.fixture
def other_applicant(register_applicant) -> tuple[int, dict[str, str]]:
    return register_applicant("second-reader")


@pytest.fixture
def claims(
    identity_client: TestClient,
    registration_database: Engine,
    applicant: tuple,
    other_applicant: tuple,
) -> list[dict]:
    with registration_database.begin() as connection:
        item_id = connection.execute(
            text(
                "INSERT INTO items (public_description, hidden_features, found_place, found_at) "
                "VALUES ('Чёрные часы', :hidden, 'Корпус на Покровке', now()) RETURNING id"
            ),
            {"hidden": _HIDDEN},
        ).scalar_one()
    result = []
    for (_, headers), details, evidence in (
        (applicant, "Анна", "Надпись 50%_скидка"),
        (other_applicant, "Пётр", "Инициалы ПВ"),
    ):
        created = identity_client.post(
            _CLAIMS,
            headers=headers,
            json={"item_id": item_id, "applicant_details": details, "ownership_evidence": evidence},
        )
        assert created.status_code == 201
        claim_id = created.json()["id"]
        response = identity_client.get(f"{_CLAIMS}/{claim_id}", headers=headers)
        assert response.status_code == 200 and _HIDDEN not in response.text
        result.append(response.json())
    return result


def test_applicant_lists_and_searches_own_claims(
    identity_client: TestClient, applicant: tuple, other_applicant: tuple, claims: list[dict]
) -> None:
    _, headers = applicant
    other_id, other_headers = other_applicant
    forged = {"author_id": other_id, "role": "responsible_staff"}
    for params, expected in (
        ({}, [claims[0]]),
        (forged, [claims[0]]),
        ({"q": "  "}, [claims[0]]),
        ({"q": "  ЧЁРН  "}, [claims[0]]),
        ({"q": "покров"}, [claims[0]]),
        ({"q": "нн"}, [claims[0]]),
        ({"q": "50%_"}, [claims[0]]),
        (forged | {"q": "инициалы"}, []),
        ({"q": _HIDDEN}, []),
    ):
        response = identity_client.get(_CLAIMS, headers=headers, params=params)
        assert response.status_code == 200 and response.json() == expected

    other = identity_client.get(_CLAIMS, headers=other_headers)
    assert other.status_code == 200 and other.json() == [claims[1]]


def test_responsible_staff_can_search_across_authors(
    identity_client: TestClient,
    registration_database: Engine,
    register_applicant,
    claims: list[dict],
) -> None:
    staff_id, headers = register_applicant("reviewer")
    with registration_database.begin() as connection:
        connection.execute(
            text("UPDATE users SET role = 'responsible_staff' WHERE id = :id"), {"id": staff_id}
        )
    for params, expected in (
        ({}, claims),
        ({"q": "ЧАСЫ"}, claims),
        ({"q": "пётр"}, [claims[1]]),
        ({"q": "ИНИЦИАЛЫ"}, [claims[1]]),
        ({"q": "%"}, [claims[0]]),
        ({"q": "_"}, [claims[0]]),
        ({"q": _HIDDEN}, []),
    ):
        response = identity_client.get(_CLAIMS, headers=headers, params=params)
        assert response.status_code == 200 and response.json() == expected
        assert _HIDDEN not in response.text and "hidden_features" not in response.text


def test_guest_and_registration_staff_cannot_list_or_search(
    identity_client: TestClient, registration_database: Engine, applicant: tuple, claims: list[dict]
) -> None:
    user_id, headers = applicant
    with registration_database.begin() as connection:
        connection.execute(
            text("UPDATE users SET role = 'registration_staff' WHERE id = :id"), {"id": user_id}
        )
    for params in ({}, {"q": "часы"}):
        guest = identity_client.get(_CLAIMS, params=params)
        assert guest.status_code == 401 and guest.headers["WWW-Authenticate"] == "Bearer"
        denied = identity_client.get(_CLAIMS, params=params, headers=headers)
        assert denied.status_code == 403
        for claim in claims:
            assert claim["ownership_evidence"] not in guest.text
            assert claim["ownership_evidence"] not in denied.text


def test_search_includes_decided_claims(
    identity_client: TestClient, registration_database: Engine, applicant: tuple, claims: list[dict]
) -> None:
    _, headers = applicant
    reason = "Другая гравировка"
    with registration_database.begin() as connection:
        connection.execute(
            text(
                "UPDATE claims SET status = 'rejected', rejection_reason = :reason WHERE id = :id"
            ),
            {"id": claims[0]["id"], "reason": reason},
        )
    response = identity_client.get(_CLAIMS, headers=headers, params={"q": "часы"})
    assert response.status_code == 200
    assert response.json() == [claims[0] | {"status": "rejected", "rejection_reason": reason}]


def test_expired_token_cannot_search(
    identity_client: TestClient, registration_database: Engine, applicant: tuple, claims: list[dict]
) -> None:
    author_id, headers = applicant
    with registration_database.begin() as connection:
        connection.execute(
            text(
                "UPDATE access_tokens SET issued_at = issued_at - interval '3 days', "
                "expires_at = expires_at - interval '3 days' WHERE user_id = :id"
            ),
            {"id": author_id},
        )
    for credentials in (headers, {"Authorization": "Bearer " + "x" * 43}):
        response = identity_client.get(_CLAIMS, headers=credentials, params={"q": "часы"})
        assert response.status_code == 401 and response.headers["WWW-Authenticate"] == "Bearer"
        assert claims[0]["ownership_evidence"] not in response.text


def test_empty_list_and_invalid_query(identity_client: TestClient, applicant: tuple) -> None:
    _, headers = applicant
    empty = identity_client.get(_CLAIMS, headers=headers)
    assert empty.status_code == 200 and empty.json() == []
    invalid = identity_client.get(_CLAIMS, params={"q": "часы\0"}, headers=headers)
    assert invalid.status_code == 422
