import os


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _cash_flow(client, headers, start: str, end: str) -> dict:
    resp = client.get(f"/api/v1/reports/cash-flow?from_date={start}&to_date={end}", headers=headers)
    assert resp.status_code == 200
    return resp.json()["data"]


def _seed_movement(client, headers) -> None:
    """One stock purchase on credit, a cash sale, a cash purchase and a payment."""
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    prod = client.post(
        "/api/v1/products",
        json={"name": "P1", "category_id": cat, "sale_price": 50, "cost_price": 20},
        headers=headers,
    ).json()["meta"]["id"]
    sup = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    cust = client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]

    stock = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": sup,
            "date": "2026-02-01T00:00:00",
            "items": [{"product_id": prod, "quantity": 5, "unit_cost": 20}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert stock.status_code == 200
    stock_id = stock.json()["meta"]["id"]

    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": cust,
            "date": "2026-03-21T00:00:00",
            "items": [{"product_id": prod, "quantity": 2, "unit_price": 50}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    )
    assert sale.status_code == 200

    paid_purchase = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": sup,
            "date": "2026-04-01T00:00:00",
            "items": [{"product_id": prod, "quantity": 1, "unit_cost": 10}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    )
    assert paid_purchase.status_code == 200

    payment = client.post(
        "/api/v1/payments",
        json={"reference_type": "PURCHASE", "reference_id": stock_id, "amount": 40, "method": "cash", "date": "2026-05-01T00:00:00"},
        headers=headers,
    )
    assert payment.status_code == 200


def test_cash_flow_counts_cash_and_bank_movements(client):
    headers = login(client)
    _seed_movement(client, headers)

    report = _cash_flow(client, headers, "2026-01-01", "2026-12-31")

    assert report["opening_balance"] == 0.0
    assert report["inflows"] == 100.0  # the cash sale
    assert report["outflows"] == 50.0  # cash purchase 10 + supplier payment 40
    assert report["net_change"] == 50.0
    assert report["closing_balance"] == 50.0

    cash = next(row for row in report["accounts"] if row["code"] == "1110")
    assert cash["opening"] == 0.0
    assert cash["inflows"] == 100.0
    assert cash["outflows"] == 50.0
    assert cash["closing"] == 50.0

    sources = {row["reference_type"]: row for row in report["by_source"]}
    assert sources["SALE_INVOICE"]["inflow"] == 100.0
    assert sources["PURCHASE_INVOICE"]["outflow"] == 10.0
    assert sources["PAYMENT"]["outflow"] == 40.0


def test_cash_flow_rolls_earlier_postings_into_the_opening_balance(client):
    headers = login(client)
    _seed_movement(client, headers)

    # A window that starts after every posting has no movement of its own.
    empty = _cash_flow(client, headers, "2027-01-01", "2027-12-31")
    assert empty["opening_balance"] == 50.0
    assert empty["inflows"] == 0.0
    assert empty["outflows"] == 0.0
    assert empty["closing_balance"] == 50.0
    assert empty["by_source"] == []

    # Splitting the year mid-way keeps the same closing balance.
    first_half = _cash_flow(client, headers, "2026-01-01", "2026-03-31")
    second_half = _cash_flow(client, headers, "2026-04-01", "2026-12-31")
    assert first_half["net_change"] == 100.0
    assert second_half["opening_balance"] == first_half["closing_balance"]
    assert second_half["closing_balance"] == first_half["closing_balance"] + second_half["net_change"]


def test_cash_flow_requires_both_dates(client):
    headers = login(client)
    assert client.get("/api/v1/reports/cash-flow", headers=headers).status_code == 400
    assert (
        client.get("/api/v1/reports/cash-flow?from_date=2026-01-01&to_date=soon", headers=headers).status_code == 400
    )
