import os


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _seed_invoice(client, headers):
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    prod = client.post("/api/v1/products", json={"name": "P1", "category_id": cat, "sale_price": 100, "cost_price": 60}, headers=headers).json()["meta"]["id"]
    sup = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    cust = client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]
    # Physical products must have stock before a sale can post.
    purchase = {
        "supplier_id": sup,
        "date": "2026-06-29T00:00:00",
        "items": [{"product_id": prod, "quantity": 5, "unit_cost": 50000}],
        "payment_method": "credit",
        "payment_status": "unpaid",
    }
    pr = client.post("/api/v1/purchase-invoices", json=purchase, headers=headers)
    assert pr.status_code == 200
    sale = {
        "customer_id": cust,
        "date": "2026-06-30T00:00:00",
        "items": [{"product_id": prod, "quantity": 2, "unit_price": 100000, "tax_pct": 9}],
        "payment_method": "cash",
        "payment_status": "paid",
    }
    r = client.post("/api/v1/sale-invoices", json=sale, headers=headers)
    assert r.status_code == 200
    return r.json()["data"]


def test_manual_journal_entry(client):
    headers = login(client)
    payload = {
        "date": "2026-06-30T00:00:00",
        "description": "Manual adjustment",
        "lines": [
            {"account_id": 1, "debit": 1000, "credit": 0},
            {"account_id": 2, "debit": 0, "credit": 1000},
        ],
    }
    resp = client.post("/api/v1/accounting/journal-entries", json=payload, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["id"] > 0


def test_manual_entry_rejects_unbalanced(client):
    headers = login(client)
    payload = {
        "date": "2026-06-30T00:00:00",
        "description": "Bad entry",
        "lines": [
            {"account_id": 1, "debit": 1000, "credit": 0},
            {"account_id": 2, "debit": 0, "credit": 500},
        ],
    }
    resp = client.post("/api/v1/accounting/journal-entries", json=payload, headers=headers)
    assert resp.status_code == 400


def test_trial_balance(client):
    headers = login(client)
    resp = client.get("/api/v1/accounting/trial-balance?date=2026-12-31", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert isinstance(body["data"], list)


def test_profit_loss(client):
    headers = login(client)
    resp = client.get("/api/v1/accounting/profit-loss?from_date=2026-01-01&to_date=2026-12-31", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["total_revenue"] >= 0


def test_balance_sheet(client):
    headers = login(client)
    resp = client.get("/api/v1/accounting/balance-sheet?date=2026-12-31", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["is_balanced"] is True


def test_balance_sheet_balanced_after_trading(client):
    headers = login(client)
    _seed_invoice(client, headers)
    body = client.get("/api/v1/accounting/balance-sheet?date=2026-12-31", headers=headers).json()
    data = body["data"]
    assert data["is_balanced"] is True
    assert data["net_profit"] != 0


def test_balance_sheet_aggregates_all_account_types(client):
    headers = login(client)
    accounts = {row["code"]: row["id"] for row in client.get("/api/v1/accounts", headers=headers).json()["data"]}
    lines = [
        {"account_id": accounts["1110"], "debit": 100, "credit": 0},
        {"account_id": accounts["4100"], "debit": 0, "credit": 100},
        {"account_id": accounts["5200"], "debit": 40, "credit": 0},
        {"account_id": accounts["1110"], "debit": 0, "credit": 40},
        {"account_id": accounts["1110"], "debit": 500, "credit": 0},
        {"account_id": accounts["2110"], "debit": 0, "credit": 500},
        {"account_id": accounts["1110"], "debit": 200, "credit": 0},
        {"account_id": accounts["3100"], "debit": 0, "credit": 200},
    ]
    created = client.post(
        "/api/v1/accounting/journal-entries",
        json={"date": "2026-06-30T00:00:00", "description": "All types", "lines": lines},
        headers=headers,
    )
    assert created.status_code == 200
    data = client.get("/api/v1/accounting/balance-sheet?date=2026-12-31", headers=headers).json()["data"]
    assert data["total_assets"] == 760
    assert data["total_liabilities"] == 500
    assert data["net_profit"] == 60
    assert data["total_equity"] == 260
    assert data["is_balanced"] is True


def test_general_ledger(client):
    headers = login(client)
    _seed_invoice(client, headers)
    resp = client.get("/api/v1/accounting/general-ledger", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert len(body["data"]) > 0


def _manual_entry(client, headers, amount=1000, description="Manual"):
    return client.post(
        "/api/v1/accounting/journal-entries",
        json={
            "date": "2026-06-30T00:00:00",
            "description": description,
            "lines": [
                {"account_id": 1, "debit": amount, "credit": 0},
                {"account_id": 2, "debit": 0, "credit": amount},
            ],
        },
        headers=headers,
    )


def test_accounting_rejects_invalid_dates(client):
    headers = login(client)
    assert client.get("/api/v1/accounting/trial-balance?date=nope", headers=headers).status_code == 400
    assert client.get("/api/v1/accounting/balance-sheet?date=nope", headers=headers).status_code == 400
    assert client.get("/api/v1/accounting/journal-entries?from_date=nope", headers=headers).status_code == 400
    assert client.get("/api/v1/accounting/journal-entries?to_date=nope", headers=headers).status_code == 400
    assert client.get("/api/v1/accounting/general-ledger?from_date=nope", headers=headers).status_code == 400
    assert client.get(
        "/api/v1/accounting/profit-loss?from_date=nope&to_date=2026-12-31", headers=headers
    ).status_code == 400
    bad_entry = client.post(
        "/api/v1/accounting/journal-entries",
        json={
            "date": "nope",
            "description": "Bad date",
            "lines": [
                {"account_id": 1, "debit": 10, "credit": 0},
                {"account_id": 2, "debit": 0, "credit": 10},
            ],
        },
        headers=headers,
    )
    assert bad_entry.status_code == 400


def test_journal_entry_detail_returns_nested_lines(client):
    headers = login(client)
    entry_id = _manual_entry(client, headers).json()["data"]["id"]

    resp = client.get(f"/api/v1/accounting/journal-entries/{entry_id}", headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["id"] == entry_id
    assert data["is_balanced"] is True
    assert data["total_debit"] == 1000
    assert data["total_credit"] == 1000
    assert len(data["lines"]) == 2
    # Lines carry the account code and name, not just a foreign key.
    assert all(line["account_code"] for line in data["lines"])
    assert len({line["account_name"] for line in data["lines"]}) == 2


def test_journal_entry_detail_missing_entry_is_404(client):
    headers = login(client)
    resp = client.get("/api/v1/accounting/journal-entries/999999", headers=headers)
    assert resp.status_code == 404


def test_journal_entries_list_is_paginated(client):
    headers = login(client)
    for i in range(3):
        assert _manual_entry(client, headers, description=f"Entry {i}").status_code == 200

    first = client.get("/api/v1/accounting/journal-entries?page=1&page_size=2", headers=headers)
    assert first.status_code == 200
    body = first.json()
    # Two ledger lines per manual entry.
    assert body["meta"] == {"page": 1, "page_size": 2, "total": 6}
    assert len(body["data"]) == 2

    last = client.get("/api/v1/accounting/journal-entries?page=3&page_size=2", headers=headers)
    assert last.status_code == 200
    assert len(last.json()["data"]) == 2


def test_journal_entries_list_limits_in_sql(client):
    from sqlalchemy import event

    from app.database import engine

    headers = login(client)
    for i in range(3):
        assert _manual_entry(client, headers, description=f"Entry {i}").status_code == 200

    statements: list[str] = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        resp = client.get("/api/v1/accounting/journal-entries?page=1&page_size=2", headers=headers)
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 2
    ledger_queries = [s for s in statements if "journal_lines" in s.lower()]
    assert any("count(" in s.lower() for s in ledger_queries)
    assert len([s for s in ledger_queries if "LIMIT" in s.upper()]) == 1
