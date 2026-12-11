import json
import os
import secrets
from http.client import HTTPConnection

from sqlalchemy import create_engine, make_url, text

SITE = "http://127.0.0.1:18137"
PROXY_PORT = 18138


def request(role, method, path, expected, token=None, body=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        headers["Content-Type"] = "application/json"
    connection = HTTPConnection("127.0.0.1", PROXY_PORT, timeout=15)
    try:
        payload = json.dumps(body).encode() if body is not None else None
        connection.request(method, SITE + path, body=payload, headers=headers)
        response = connection.getresponse()
        data = response.read()
        print(f"{role:18} {method:5} {path:32} {response.status}")
        if response.status != expected:
            raise RuntimeError(f"{method} {path}: expected {expected}, got {response.status}")
        return json.loads(data) if data else None
    finally:
        connection.close()


def register(role, database):
    login = f"demo-{secrets.token_hex(8)}"
    credentials = {"login": login, "password": secrets.token_urlsafe(24)}
    user = request(role, "POST", "/auth/register", 201, body=credentials)
    if role in {"registration_staff", "responsible_staff"}:
        with database.begin() as connection:
            updated = connection.execute(
                text("UPDATE users SET role=:role WHERE id=:id AND login=:login"),
                {"role": role, "id": user["id"], "login": login},
            )
            if updated.rowcount != 1:
                raise RuntimeError("Staff fixture was not created in the stand database")
    return request(role, "POST", "/auth/get_token", 200, body=credentials)["access_token"]


def main():
    url = make_url(os.environ["LOCATE_DATABASE_URL"])
    if url.database != "locate_ek3_dast" or url.host not in {None, "127.0.0.1", "localhost"}:
        raise ValueError("Use a separate local locate_ek3_dast database")
    if "host" in url.query and not str(url.query["host"]).startswith("/"):
        raise ValueError("Use a local PostgreSQL socket")
    database = create_engine(url)
    try:
        with database.connect() as connection:
            if connection.scalar(text("SELECT count(*) FROM users")):
                raise ValueError("Start with an empty migrated stand database")
        author = register("applicant", database)
        other = register("second_applicant", database)
        desk = register("registration_staff", database)
        reviewer = register("responsible_staff", database)
    finally:
        database.dispose()

    marker = "demo-inside-case"
    item_fields = {
        "public_description": "Demo watch",
        "found_place": "Demo desk",
        "found_at": "2026-12-01T10:00:00Z",
        "hidden_features": marker,
    }
    item = request("registration_staff", "POST", "/items", 201, desk, item_fields)
    public = request("guest", "GET", f"/items/{item['id']}", 200)
    assert "hidden_features" not in public and marker not in json.dumps(public)
    assert request("guest", "GET", "/items?q=" + marker, 200) == []
    claim_fields = {
        "item_id": item["id"],
        "applicant_details": "Demo owner",
        "ownership_evidence": "Demo note",
    }
    claim = request("applicant", "POST", "/claims", 201, author, claim_fields)
    path = f"/claims/{claim['id']}"
    details = request("applicant", "GET", path, 200, author)
    assert details["item"] == public and details["ownership_evidence"] == "Demo note"
    assert request("second_applicant", "GET", "/claims?q=Demo", 200, other) == []
    change = {"ownership_evidence": "Updated demo note"}
    request("applicant", "PATCH", path, 204, author, change)
    request("guest", "GET", path, 401)
    request("second_applicant", "GET", path, 404, other)
    request("applicant", "GET", path + "/review", 403, author)
    review = request("responsible_staff", "GET", path + "/review", 200, reviewer)
    assert review["hidden_features"] == marker
    decision = {"decision": "approved"}
    request("responsible_staff", "POST", path + "/decision", 200, reviewer, decision)
    request("applicant", "PATCH", path, 409, author, change)
    issue = f"/items/{item['id']}/issuances"
    request("responsible_staff", "POST", issue, 201, reviewer, {"claim_id": claim["id"]})
    request("responsible_staff", "POST", issue, 409, reviewer, {"claim_id": claim["id"]})
    request("applicant", "POST", "/auth/revoke", 204, author)
    request("applicant", "GET", path, 401, author)


if __name__ == "__main__":
    main()
