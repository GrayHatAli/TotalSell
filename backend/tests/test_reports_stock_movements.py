import os


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _movements(client, headers, start: str, end: str, product_id: int | None = None) -> dict:
    qs = f"?from_date={start}&to_date={end}"
    if product_id is not None:
        qs += f"&product_id={product_id}"
    resp = client.get(f"/api/v1/reports/stock-movements{qs}", headers=headers)
    assert resp.status_code == 200
    return resp.json()["data"]


def _seed(client, headers) -> dict:
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    prod = client.post(
        "/api/v1/products", json={"name": "P1", "category_id": cat, "sale_price": 100, "cost_price": 50}, headers=headers
    ).json()["meta"]["id"]
    other = client.post(
        "/api/v1/products", json={"name": "P2", "category_id": cat, "sale_price": 100, "cost_price": 50}, headers=headers
    ).json()["meta"]["id"]
    sup = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    cust = client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]
    assert client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": sup,
            "date": "2026-03-01T00:00:00",
            "items": [{"product_id": prod, "quantity": 5, "unit_cost": 50}, {"product_id": other, "quantity": 2, "unit_cost": 20}],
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
            "items": [{"product_id": prod, "quantity": 2, "unit_price": 100}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    ).status_code == 200
    return {"prod": prod, "other": other}


def test_stock_movements_lists_movements_with_totals(client):
    headers = login(client)
    seeded = _seed(client, headers)

    report = _movements(client, headers, "2026-01-01", "2026-12-31")

    assert report["movement_count"] == 3
    assert report["in_quantity"] == 7.0
    assert report["out_quantity"] == 2.0
    assert report["net_quantity"] == 5.0
    newest = report["movements"][0]
    assert newest["movement_type"] == "OUT"
    assert newest["product_name"] == "P1"
    assert newest["quantity"] == 2.0
    assert newest["value"] == 100.0
    assert newest["reference_type"] == "SALE_INVOICE"
    assert any(row["product_id"] == seeded["other"] for row in report["movements"])


def test_stock_movements_filters_by_product_and_window(client):
    headers = login(client)
    seeded = _seed(client, headers)

    only_p1 = _movements(client, headers, "2026-01-01", "2026-12-31", seeded["prod"])
    assert only_p1["movement_count"] == 2
    assert {row["product_id"] for row in only_p1["movements"]} == {seeded["prod"]}
    assert only_p1["in_quantity"] == 5.0
    assert only_p1["out_quantity"] == 2.0

    # Movements are dated by when they were recorded, so a past-only window is empty.
    past = _movements(client, headers, "2020-01-01", "2020-12-31")
    assert past["movement_count"] == 0
    assert past["movements"] == []


def test_stock_movements_rejects_bad_requests(client):
    headers = login(client)
    assert client.get("/api/v1/reports/stock-movements?from_date=2026-01-01", headers=headers).status_code == 400
    assert (
        client.get("/api/v1/reports/stock-movements?from_date=nope&to_date=2026-12-31", headers=headers).status_code
        == 400
    )
    assert client.get("/api/v1/reports/stock-movements?from_date=2026-01-01&to_date=2026-12-31").status_code == 401
