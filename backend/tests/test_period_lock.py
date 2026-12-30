import os
from datetime import date, timedelta

from app.database import SessionLocal
from app.models.journal import JournalEntry
from app.models.period import FiscalYear
from app.models.sale import SaleInvoice
from app.services.periods import default_fiscal_year_end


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


def _manual_entry(date: str, debit_account: int = 1, credit_account: int = 2, amount: str = "10.00") -> dict:
    return {
        "date": date,
        "description": "test",
        "lines": [
            {"account_id": debit_account, "debit": amount, "credit": "0"},
            {"account_id": credit_account, "debit": "0", "credit": amount},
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


def _fiscal_year(client, headers, title: str) -> dict:
    listed = client.get("/api/v1/accounting/fiscal-years", headers=headers).json()["data"]
    return next(row for row in listed if row["title"] == title)


def _clear_fiscal_years() -> None:
    db = SessionLocal()
    try:
        db.query(FiscalYear).delete()
        db.commit()
    finally:
        db.close()


def test_a_closed_year_rejects_manual_journal_entries(client):
    headers = login(client)

    fy = _fiscal_year(client, headers, "FY 2026")
    closed = client.post(f"/api/v1/accounting/fiscal-years/{fy['id']}/close", headers=headers)
    assert closed.status_code == 200
    assert closed.json()["data"]["lock_date"] is not None
    assert closed.json()["data"]["closing_entry_id"] is None

    blocked = client.post("/api/v1/accounting/journal-entries", json=_manual_entry("2026-01-15"), headers=headers)
    assert blocked.status_code == 400
    assert "FY 2026 is locked" in blocked.json()["error"]["message"]

    # The previous year is still open.
    assert client.post("/api/v1/accounting/journal-entries", json=_manual_entry("2025-01-15"), headers=headers).status_code == 200


def test_date_outside_every_fiscal_year_is_rejected(client):
    headers = login(client)
    response = client.post("/api/v1/accounting/journal-entries", json=_manual_entry("2031-01-15"), headers=headers)
    assert response.status_code == 400
    assert "No fiscal year covers" in response.json()["error"]["message"]


def test_fiscal_years_list_and_contiguous_next_year(client):
    headers = login(client)

    listed = client.get("/api/v1/accounting/fiscal-years", headers=headers).json()["data"]
    assert [row["title"] for row in listed] == ["FY 2025", "FY 2026"]

    created = client.post(
        "/api/v1/accounting/fiscal-years",
        json={"title": "1405 Q4"},
        headers=headers,
    )
    assert created.status_code == 200
    data = created.json()["data"]
    assert data["start_date"] == "2027-01-01"
    assert data["end_date"] == default_fiscal_year_end(date(2027, 1, 1)).isoformat()
    assert data["lock_date"] is None

    # Gap and overlap are both rejected: the start is locked to previous end + 1 day.
    gap = client.post(
        "/api/v1/accounting/fiscal-years",
        json={"title": "Gap", "start_date": data["end_date"], "end_date": "2028-03-20"},
        headers=headers,
    )
    assert gap.status_code == 400
    assert "one day after" in gap.json()["error"]["message"]

    # A year longer than 366 days is rejected.
    expected_next = (date.fromisoformat(data["end_date"]) + timedelta(days=1)).isoformat()
    too_long_end = (date.fromisoformat(expected_next) + timedelta(days=366)).isoformat()
    too_long = client.post(
        "/api/v1/accounting/fiscal-years",
        json={"title": "Long", "start_date": expected_next, "end_date": too_long_end},
        headers=headers,
    )
    assert too_long.status_code == 400
    assert "366 days" in too_long.json()["error"]["message"]


def test_first_year_defaults_and_esfand_30_edge_cases(client):
    headers = login(client)
    _clear_fiscal_years()

    today = date.today()
    first = client.post("/api/v1/accounting/fiscal-years", json={"title": "First"}, headers=headers)
    assert first.status_code == 200
    data = first.json()["data"]
    assert data["start_date"] == today.isoformat()
    assert data["end_date"] == default_fiscal_year_end(today).isoformat()

    # Founded on 30 Esfand of a leap year (1403/12/30 = 2025-03-20): a one-day year is valid.
    _clear_fiscal_years()
    short = client.post(
        "/api/v1/accounting/fiscal-years",
        json={"title": "Founded at year end", "start_date": "2025-03-20", "end_date": "2025-03-20"},
        headers=headers,
    )
    assert short.status_code == 200

    # Next year starts the day after, and a full leap year of 366 days is allowed.
    _clear_fiscal_years()
    leap = client.post(
        "/api/v1/accounting/fiscal-years",
        json={"title": "Leap year", "start_date": "2024-03-20", "end_date": "2025-03-20"},
        headers=headers,
    )
    assert leap.status_code == 200


def test_closing_year_posts_closing_entry_and_keeps_profit_loss_report(client):
    headers = login(client)
    accounts = {row["code"]: row["id"] for row in client.get("/api/v1/accounts", headers=headers).json()["data"]}
    revenue = accounts["4100"]
    expense = accounts["5200"]
    cash = accounts["1110"]

    # Revenue 1000 and expense 400 in FY 2026 -> net profit 600.
    assert client.post(
        "/api/v1/accounting/journal-entries",
        json=_manual_entry("2026-06-30", debit_account=cash, credit_account=revenue, amount="1000.00"),
        headers=headers,
    ).status_code == 200
    assert client.post(
        "/api/v1/accounting/journal-entries",
        json=_manual_entry("2026-06-30", debit_account=expense, credit_account=cash, amount="400.00"),
        headers=headers,
    ).status_code == 200

    fy = _fiscal_year(client, headers, "FY 2026")
    closed = client.post(f"/api/v1/accounting/fiscal-years/{fy['id']}/close", headers=headers)
    assert closed.status_code == 200
    assert closed.json()["data"]["closing_entry_id"] is not None

    closing = client.get(
        "/api/v1/accounting/journal-entries?reference_type=CLOSING", headers=headers
    ).json()["data"]
    by_account = {}
    for row in closing:
        by_account[row["account_id"]] = by_account.get(row["account_id"], 0) + row["debit"] - row["credit"]
    assert by_account[revenue] == 1000.0  # revenue debited to zero
    assert by_account[expense] == -400.0  # expense credited to zero
    assert by_account[accounts["3200"]] == -600.0  # retained earnings credited with profit

    # The profit/loss report for the closed year still shows the real trading result.
    pnl = client.get(
        "/api/v1/accounting/profit-loss?from_date=2026-01-01&to_date=2026-12-31", headers=headers
    ).json()["data"]
    assert pnl["total_revenue"] == 1000.0
    assert pnl["total_expenses"] == 400.0
    assert pnl["net_profit"] == 600.0

    trial = client.get("/api/v1/accounting/trial-balance?date=2026-12-31", headers=headers).json()["data"]
    balances = {row["code"]: row["balance"] for row in trial}
    assert balances["4100"] == 0.0
    assert balances["5200"] == 0.0
    assert balances["3200"] == -600.0
    sheet = client.get("/api/v1/accounting/balance-sheet?date=2026-12-31", headers=headers).json()["data"]
    assert sheet["is_balanced"] is True

    again = client.post(f"/api/v1/accounting/fiscal-years/{fy['id']}/close", headers=headers)
    assert again.status_code == 400
    assert "already closed" in again.json()["error"]["message"]


def test_closing_a_loss_year_debits_retained_earnings(client):
    headers = login(client)
    accounts = {row["code"]: row["id"] for row in client.get("/api/v1/accounts", headers=headers).json()["data"]}
    assert client.post(
        "/api/v1/accounting/journal-entries",
        json=_manual_entry("2025-06-01", debit_account=accounts["5200"], credit_account=accounts["1110"], amount="500.00"),
        headers=headers,
    ).status_code == 200

    fy = _fiscal_year(client, headers, "FY 2025")
    assert client.post(f"/api/v1/accounting/fiscal-years/{fy['id']}/close", headers=headers).status_code == 200
    closing = client.get(
        "/api/v1/accounting/journal-entries?reference_type=CLOSING", headers=headers
    ).json()["data"]
    lines = {row["account_code"]: row for row in closing}
    assert lines["5200"]["credit"] == 500.0
    assert lines["3200"]["debit"] == 500.0


def test_a_closed_year_blocks_invoice_posting(client):
    headers = login(client)
    product_id, customer_id = _seed(client, headers)
    fy = _fiscal_year(client, headers, "FY 2026")
    client.post(f"/api/v1/accounting/fiscal-years/{fy['id']}/close", headers=headers)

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
    assert "FY 2026 is locked" in sale.json()["error"]["message"]
    db = SessionLocal()
    try:
        assert db.query(SaleInvoice).count() == 0
        assert db.query(JournalEntry).count() == 0
    finally:
        db.close()


def test_only_an_admin_can_create_and_close_a_fiscal_year(client):
    admin = login(client)
    created = client.post(
        "/api/v1/auth/users",
        json={"email": "staff@example.com", "password": "StaffPass123!"},
        headers=admin,
    )
    assert created.status_code == 201
    staff = login(client, "staff@example.com", "StaffPass123!")

    assert client.post("/api/v1/accounting/fiscal-years", json={"title": "Nope"}, headers=staff).status_code == 403
    fy = _fiscal_year(client, admin, "FY 2026")
    assert client.post(f"/api/v1/accounting/fiscal-years/{fy['id']}/close", headers=staff).status_code == 403
