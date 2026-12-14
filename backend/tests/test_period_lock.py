import os

from app.database import SessionLocal
from app.models.journal import JournalEntry
from app.models.sale import SaleInvoice


def login(client, email: str | None = None, password: str | None = None) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": email or os.environ["ADMIN_EMAIL"],
            "password": password or os.environ["ADMIN_PASSWORD"],
        },
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _manual_entry(date: str) -> dict:
    return {
        "date": date,
        "description": "opening",
        "lines": [
            {"account_id": 1, "debit": "10.00", "credit": "0"},
            {"account_id": 2, "debit": "0", "credit": "10.00"},
        ],
    }


def _seed(client, headers) -> tuple[int, int]:
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    prod = client.post(
        "/api/v1/products",
        json={"name": "P1", "category_id": cat, "sale_price": 100, "cost_price": 60},
        headers=headers,
    ).json()["meta"]["id"]
    cust = client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]
    return prod, cust


def test_a_locked_year_rejects_manual_journal_entries(client):
    headers = login(client)

    assert client.post("/api/v1/accounting/fiscal-years/2026/lock", headers=headers).status_code == 200
    blocked = client.post("/api/v1/accounting/journal-entries", json=_manual_entry("2026-01-15"), headers=headers)
    assert blocked.status_code == 400
    assert "2026 is locked" in blocked.json()["error"]["message"]

    # The previous year is still open.
    assert client.post("/api/v1/accounting/journal-entries", json=_manual_entry("2025-01-15"), headers=headers).status_code == 200


def test_fiscal_years_list_and_unlock(client):
    headers = login(client)
    client.post("/api/v1/accounting/fiscal-years/2026/lock", headers=headers)

    listed = client.get("/api/v1/accounting/fiscal-years", headers=headers).json()["data"]
    assert [row["year"] for row in listed] == [2026]

    unlocked = client.delete("/api/v1/accounting/fiscal-years/2026/lock", headers=headers)
    assert unlocked.status_code == 200
    assert unlocked.json()["data"]["unlocked"] is True
    assert client.get("/api/v1/accounting/fiscal-years", headers=headers).json()["data"] == []
    assert client.post("/api/v1/accounting/journal-entries", json=_manual_entry("2026-01-15"), headers=headers).status_code == 200


def test_a_locked_year_blocks_invoice_posting(client):
    headers = login(client)
    product_id, customer_id = _seed(client, headers)
    client.post("/api/v1/accounting/fiscal-years/2026/lock", headers=headers)

    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer_id,
            "date": "2026-06-30T00:00:00",
            "items": [{"product_id": product_id, "quantity": 1, "unit_price": 100}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )

    assert sale.status_code == 422
    assert "2026 is locked" in sale.json()["error"]["message"]
    db = SessionLocal()
    try:
        assert db.query(SaleInvoice).count() == 0
        assert db.query(JournalEntry).count() == 0
    finally:
        db.close()


def test_only_an_admin_can_lock_a_year(client):
    admin = login(client)
    created = client.post(
        "/api/v1/auth/users",
        json={"email": "staff@example.com", "password": "StaffPass123!"},
        headers=admin,
    )
    assert created.status_code == 201
    staff = login(client, "staff@example.com", "StaffPass123!")

    assert client.post("/api/v1/accounting/fiscal-years/2026/lock", headers=staff).status_code == 403
    assert client.delete("/api/v1/accounting/fiscal-years/2026/lock", headers=staff).status_code == 403
