import os


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _by_category(client, headers, start: str, end: str) -> dict:
    resp = client.get(f"/api/v1/reports/sales-by-category?from_date={start}&to_date={end}", headers=headers)
    assert resp.status_code == 200
    return resp.json()["data"]


def _seed(client, headers) -> None:
    """Two categories with one product each, one sale of both, and a partial return."""
    cat_a = client.post("/api/v1/categories", json={"name": "CatA"}, headers=headers).json()["meta"]["id"]
    cat_b = client.post("/api/v1/categories", json={"name": "CatB"}, headers=headers).json()["meta"]["id"]
    prod_a = client.post(
        "/api/v1/products", json={"name": "A", "category_id": cat_a, "sale_price": 100, "cost_price": 50}, headers=headers
    ).json()["meta"]["id"]
    prod_b = client.post(
        "/api/v1/products", json={"name": "B", "category_id": cat_b, "sale_price": 50, "cost_price": 20}, headers=headers
    ).json()["meta"]["id"]
    sup = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    cust = client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]

    purchase = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": sup,
            "date": "2026-02-01T00:00:00",
            "items": [
                {"product_id": prod_a, "quantity": 5, "unit_cost": 50},
                {"product_id": prod_b, "quantity": 5, "unit_cost": 20},
            ],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert purchase.status_code == 200

    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": cust,
            "date": "2026-03-21T00:00:00",
            "items": [
                {"product_id": prod_a, "quantity": 2, "unit_price": 100},
                {"product_id": prod_b, "quantity": 1, "unit_price": 50},
            ],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    )
    assert sale.status_code == 200

    returned = client.post(
        f"/api/v1/sale-invoices/{sale.json()['meta']['id']}/returns",
        json={"items": [{"product_id": prod_a, "quantity": 1}]},
        headers=headers,
    )
    assert returned.status_code == 200


def test_sales_by_category_nets_returns_and_reconciles(client):
    headers = login(client)
    _seed(client, headers)

    report = _by_category(client, headers, "2026-01-01", "2026-12-31")
    rows = {row["name"]: row for row in report["by_category"]}

    assert rows["CatA"]["total"] == 100.0  # 2 x 100 sold, 1 x 100 returned
    assert rows["CatA"]["quantity"] == 1.0
    assert rows["CatB"]["total"] == 50.0
    assert report["total_revenue"] == 150.0

    # The same window through the sales report must give the same revenue.
    sales = client.get("/api/v1/reports/sales?from_date=2026-01-01&to_date=2026-12-31", headers=headers).json()["data"]
    assert sales["total_revenue"] == report["total_revenue"]
    assert sum(row["total"] for row in report["by_category"]) == report["total_revenue"]


def test_sales_by_category_is_empty_outside_the_window(client):
    headers = login(client)
    _seed(client, headers)

    report = _by_category(client, headers, "2027-01-01", "2027-12-31")

    assert report["total_revenue"] == 0.0
    assert report["by_category"] == []


def test_sales_by_category_requires_both_dates(client):
    headers = login(client)
    assert client.get("/api/v1/reports/sales-by-category", headers=headers).status_code == 400
    assert (
        client.get("/api/v1/reports/sales-by-category?from_date=2026-01-01&to_date=soon", headers=headers).status_code
        == 400
    )
