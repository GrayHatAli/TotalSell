from app.database import SessionLocal
from app.models.journal import JournalEntry


def _login(client) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMe123!"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def _payload(lines: list[dict], year: int = 2026) -> dict:
    return {"year": year, "lines": lines}


def test_opening_balances_post_one_balanced_entry(client):
    headers = _login(client)

    response = client.post(
        "/api/v1/accounting/opening-balances",
        json=_payload(
            [
                {"account_id": 1, "debit": "5000.00"},
                {"account_id": 8, "credit": "5000.00"},
            ]
        ),
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["data"]["date"].startswith("2026-01-01")

    ledger = client.get(
        "/api/v1/accounting/general-ledger?reference_type=OPENING", headers=headers
    ).json()["data"]
    assert len(ledger) == 2
    assert sum(row["debit"] for row in ledger) == sum(row["credit"] for row in ledger) == 5000.0

    trial = client.get("/api/v1/accounting/trial-balance?date=2026-12-31", headers=headers).json()["data"]
    cash = next(row for row in trial if row["code"] == "1110")
    assert cash["balance"] == 5000.0


def test_opening_balances_must_balance(client):
    response = client.post(
        "/api/v1/accounting/opening-balances",
        json=_payload(
            [
                {"account_id": 1, "debit": "5000.00"},
                {"account_id": 8, "credit": "4000.00"},
            ]
        ),
        headers=_login(client),
    )

    assert response.status_code == 400
    assert "do not equal credits" in response.json()["error"]["message"]


def test_a_year_takes_only_one_opening_entry(client):
    headers = _login(client)
    payload = _payload(
        [
            {"account_id": 1, "debit": "10.00"},
            {"account_id": 8, "credit": "10.00"},
        ]
    )

    assert client.post("/api/v1/accounting/opening-balances", json=payload, headers=headers).status_code == 200
    duplicate = client.post("/api/v1/accounting/opening-balances", json=payload, headers=headers)

    assert duplicate.status_code == 400
    assert "already has an opening balance" in duplicate.json()["error"]["message"]
    db = SessionLocal()
    try:
        assert db.query(JournalEntry).filter(JournalEntry.reference_type == "OPENING").count() == 1
    finally:
        db.close()


def test_a_locked_year_rejects_the_opening_entry(client):
    headers = _login(client)
    fiscal_years = client.get("/api/v1/accounting/fiscal-years", headers=headers).json()["data"]
    fy_2026 = next(row for row in fiscal_years if row["title"] == "FY 2026")
    client.post(f"/api/v1/accounting/fiscal-years/{fy_2026['id']}/close", headers=headers)

    response = client.post(
        "/api/v1/accounting/opening-balances",
        json=_payload(
            [
                {"account_id": 1, "debit": "10.00"},
                {"account_id": 8, "credit": "10.00"},
            ]
        ),
        headers=headers,
    )

    assert response.status_code == 400
    assert "locked" in response.json()["error"]["message"]


def test_staff_cannot_post_opening_balances(client):
    admin = _login(client)
    created = client.post(
        "/api/v1/auth/users",
        json={"email": "staff@example.com", "password": "StaffPass123!"},
        headers=admin,
    )
    assert created.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@example.com", "password": "StaffPass123!"},
    )
    staff = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

    response = client.post(
        "/api/v1/accounting/opening-balances",
        json=_payload(
            [
                {"account_id": 1, "debit": "10.00"},
                {"account_id": 8, "credit": "10.00"},
            ]
        ),
        headers=staff,
    )

    assert response.status_code == 403
