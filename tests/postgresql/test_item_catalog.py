import pytest
from sqlalchemy import text

_ITEM = {
    "public_description": "Синие часы",
    "hidden_features": "Гравировка Z61",
    "found_place": "Библиотека",
    "found_at": "2026-12-01T10:00:00Z",
}


@pytest.fixture
def staff_headers(register_applicant, registration_database):
    def create(role):
        user_id, headers = register_applicant(role)
        with registration_database.begin() as connection:
            connection.execute(
                text("UPDATE users SET role = :role WHERE id = :id"), {"role": role, "id": user_id}
            )
        return headers

    return create


def test_hidden_features_across_catalog_claim_and_review(identity_client, applicant, staff_headers):
    client = identity_client
    desk = staff_headers("registration_staff")
    reviewer = staff_headers("responsible_staff")
    created = client.post("/items", headers=desk, json=_ITEM)
    assert created.status_code == 201
    item = created.json()
    assert set(item) == {"id", "status", "public_description", "found_place", "found_at"}
    assert item["status"] == "on_hold"
    url = f"/items/{item['id']}"
    changed = {"hidden_features": "Метка X73", "found_place": "Архив"}
    patched = client.patch(url, headers=desk, json=changed)
    assert patched.status_code == 200
    public = item | {"found_place": "Архив"}
    assert patched.json() == public
    for headers in ({}, applicant[1]):
        assert client.get(url, headers=headers).json() == public
        assert client.get("/items", headers=headers).json() == [public]
        for query, expected in (("чАсЫ", [public]), ("Метка X73", []), ("%", [])):
            assert client.get("/items", headers=headers, params={"q": query}).json() == expected

    body = {"item_id": item["id"], "applicant_details": "Заявитель", "ownership_evidence": "Фото"}
    claim = client.post("/claims", headers=applicant[1], json=body)
    assert claim.status_code == 201
    claim_url = f"/claims/{claim.json()['id']}"
    details = client.get(claim_url, headers=applicant[1])
    assert details.json()["item"] == public
    assert details.json()["ownership_evidence"] == "Фото"
    assert changed["hidden_features"] not in details.text
    review = client.get(f"{claim_url}/review", headers=reviewer)
    assert review.json()["hidden_features"] == changed["hidden_features"]


def test_only_desk_can_write_and_invalid_edit_is_atomic(identity_client, applicant, staff_headers):
    client = identity_client
    desk = staff_headers("registration_staff")
    item = client.post("/items", headers=desk, json=_ITEM).json()
    url = f"/items/{item['id']}"
    reviewer = staff_headers("responsible_staff")
    edit = {"found_place": "Склад"}
    for headers, status in (({}, 401), (applicant[1], 403), (reviewer, 403)):
        assert client.post("/items", headers=headers, json=_ITEM).status_code == status
        assert client.patch(url, headers=headers, json=edit).status_code == status
    for changes in ({}, {"found_at": None}, {"public_description": " "}, {"status": "issued"}):
        assert client.patch(url, headers=desk, json=changes).status_code == 422
    for when in ("2026-12-01T10:00:00", "9999-12-31T23:59:59-05:00", "0001-01-01T00:00:00+05:00"):
        assert client.patch(url, headers=desk, json={"found_at": when}).status_code == 422
    invalid = client.patch(url, headers=desk, json={"found_place": "Склад", "id": 42})
    assert invalid.status_code == 422
    assert client.post("/items", headers=desk, json=_ITEM | {"status": "issued"}).status_code == 422
    assert client.get("/items").json() == [item]
    assert client.get("/items/12345").status_code == 404
    assert client.patch("/items/12345", headers=desk, json=edit).status_code == 404
