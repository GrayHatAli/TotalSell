import os


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _seed(client, headers) -> dict:
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    prod = client.post(
        "/api/v1/products",
        json={"name": "P1", "category_id": cat, "sale_price": 100, "cost_price": 50},
        headers=headers,
    ).json()["meta"]["id"]
    sup = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    cust = client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]
    assert client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": sup,
            "date": "2026-03-01T00:00:00",
            "items": [{"product_id": prod, "quantity": 5, "unit_cost": 60}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    ).status_code == 200
    assert client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": cust,
            "date": "2026-03-02T00:00:00",
            "items": [{"product_id": prod, "quantity": 2, "unit_price": 120}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    ).status_code == 200
    return {"prod": prod}


def test_price_history_records_product_and_invoice_prices(client):
    headers = login(client)
    seeded = _seed(client, headers)
    prod = seeded["prod"]

    # Editing the sale price records a new observation.
    assert client.patch(f"/api/v1/products/{prod}", json={"sale_price": 130}, headers=headers).status_code == 200
    # Saving the same price again must not add a duplicate row.
    assert client.patch(f"/api/v1/products/{prod}", json={"sale_price": 130}, headers=headers).status_code == 200

    report = client.get(f"/api/v1/reports/product-prices?product_id={prod}", headers=headers).json()["data"]
    assert report["product"]["id"] == prod
    purchase_prices = [row["price"] for row in report["purchase_history"]]
    sale_prices = [row["price"] for row in report["sale_history"]]
    assert 50.0 in purchase_prices and 60.0 in purchase_prices
    assert sale_prices.count(130.0) == 1
    assert {100.0, 120.0, 130.0} <= set(sale_prices)

    # Date filter keeps only the invoice-dated events.
    march = client.get(
        f"/api/v1/reports/product-prices?product_id={prod}&from_date=2026-03-01&to_date=2026-03-31",
        headers=headers,
    ).json()["data"]
    assert [row["price"] for row in march["purchase_history"]] == [60.0]
    assert [row["price"] for row in march["sale_history"]] == [120.0]


def test_price_history_rejects_bad_requests(client):
    headers = login(client)
    prod = _seed(client, headers)["prod"]
    assert client.get("/api/v1/reports/product-prices", headers=headers).status_code == 400
    assert client.get("/api/v1/reports/product-prices?product_id=99999", headers=headers).status_code == 404
    assert (
        client.get(f"/api/v1/reports/product-prices?product_id={prod}&from_date=nope", headers=headers).status_code
        == 400
    )
    assert client.get(f"/api/v1/reports/product-prices?product_id={prod}").status_code == 401


def test_stock_history_running_balance(client):
    headers = login(client)
    prod = _seed(client, headers)["prod"]

    report = client.get(f"/api/v1/reports/product-inventory-history?product_id={prod}", headers=headers).json()["data"]
    assert report["opening_quantity"] == 0.0
    assert report["movement_count"] == 2
    assert [p["quantity_change"] for p in report["points"]] == [5.0, -2.0]
    assert [p["balance"] for p in report["points"]] == [5.0, 3.0]
    assert report["closing_quantity"] == 3.0
    assert report["net_change"] == 3.0

    # A window after every movement opens at the full balance and does not move.
    future = client.get(
        f"/api/v1/reports/product-inventory-history?product_id={prod}&from_date=2030-01-01&to_date=2030-12-31",
        headers=headers,
    ).json()["data"]
    assert future["opening_quantity"] == 3.0
    assert future["points"] == []
    assert future["closing_quantity"] == 3.0

    assert (
        client.get("/api/v1/reports/product-inventory-history", headers=headers).status_code == 400
    )
    assert (
        client.get(f"/api/v1/reports/product-inventory-history?product_id={prod}").status_code == 401
    )
