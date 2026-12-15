import os


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _seed_sale(client, headers):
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
    return r.json()["meta"]["id"]


def test_sales_report(client):
    headers = login(client)
    sale_id = _seed_sale(client, headers)
    resp = client.get("/api/v1/reports/sales?from_date=2026-01-01&to_date=2026-12-31", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["invoice_count"] >= 1


def test_sales_report_to_date_includes_the_whole_last_day(client):
    headers = login(client)
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    prod = client.post(
        "/api/v1/products", json={"name": "P1", "category_id": cat, "sale_price": 100, "cost_price": 60}, headers=headers
    ).json()["meta"]["id"]
    sup = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    assert client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": sup,
            "date": "2026-03-20T00:00:00",
            "items": [{"product_id": prod, "quantity": 2, "unit_cost": 50}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    ).status_code == 200
    assert client.post(
        "/api/v1/sale-invoices",
        json={
            "date": "2026-03-21T10:00:00",
            "items": [{"product_id": prod, "quantity": 1, "unit_price": 100}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    ).status_code == 200

    report = client.get(
        "/api/v1/reports/sales?from_date=2026-03-21&to_date=2026-03-21", headers=headers
    ).json()["data"]

    assert report["invoice_count"] == 1
    assert report["total_revenue"] == 100.0


def test_sales_report_is_net_of_returns(client):
    headers = login(client)
    sale_id = _seed_sale(client, headers)
    invoice = client.get(f"/api/v1/sale-invoices/{sale_id}", headers=headers).json()["data"]
    product_id = invoice["items"][0]["product_id"]

    ret = client.post(
        f"/api/v1/sale-invoices/{sale_id}/returns",
        json={"items": [{"product_id": product_id, "quantity": 2}]},
        headers=headers,
    )
    assert ret.status_code == 200
    return_total = ret.json()["data"]["total"]

    report = client.get("/api/v1/reports/sales?from_date=2026-01-01&to_date=2026-12-31", headers=headers).json()["data"]
    assert report["returns_total"] == return_total
    assert report["total_revenue"] == invoice["total"] - return_total
    # The per-customer and per-product parts are net of the same return.
    assert report["by_customer"][0]["total"] == report["total_revenue"]
    product_row = next(row for row in report["by_product"] if row["product_id"] == product_id)
    assert product_row["total"] == report["total_revenue"]
    assert product_row["quantity"] == 0.0


def test_purchase_report(client):
    headers = login(client)
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    prod = client.post("/api/v1/products", json={"name": "P1", "category_id": cat, "sale_price": 100, "cost_price": 60}, headers=headers).json()["meta"]["id"]
    sup = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    purchase = {
        "supplier_id": sup,
        "date": "2026-06-30T00:00:00",
        "items": [{"product_id": prod, "quantity": 2, "unit_cost": 50000}],
        "payment_method": "credit",
        "payment_status": "unpaid",
    }
    client.post("/api/v1/purchase-invoices", json=purchase, headers=headers)
    resp = client.get("/api/v1/reports/purchases?from_date=2026-01-01&to_date=2026-12-31", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["invoice_count"] >= 1


def test_inventory_report(client):
    headers = login(client)
    resp = client.get("/api/v1/reports/inventory", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert "items" in body["data"]


def test_invoice_pdf(client):
    headers = login(client)
    sale_id = _seed_sale(client, headers)
    resp = client.get(f"/api/v1/reports/invoices/{sale_id}/pdf?type=sale", headers=headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert "attachment" in resp.headers["content-disposition"]
    assert resp.content.startswith(b"%PDF-")


def test_report_excel(client):
    headers = login(client)
    _seed_sale(client, headers)
    resp = client.get("/api/v1/reports/sales/excel?from_date=2026-01-01&to_date=2026-12-31", headers=headers)
    assert resp.status_code == 200
    assert "spreadsheetml" in resp.headers["content-type"]
    assert "attachment" in resp.headers["content-disposition"]
    assert resp.content.startswith(b"PK")  # xlsx is a zip archive


def test_report_csv(client):
    headers = login(client)
    _seed_sale(client, headers)
    resp = client.get(
        "/api/v1/reports/sales/csv?from_date=2026-01-01&to_date=2026-12-31", headers=headers
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert "sales-report.csv" in resp.headers["content-disposition"]
    lines = resp.content.decode("utf-8-sig").splitlines()
    assert lines[0] == "Product,Total,Quantity"
    assert len(lines) > 1


def test_report_csv_inventory_and_invalid_type(client):
    headers = login(client)
    inv = client.get("/api/v1/reports/inventory/csv", headers=headers)
    assert inv.status_code == 200
    assert inv.content.decode("utf-8-sig").splitlines()[0] == "Product,SKU,Stock,Min Stock,Low Stock"

    bad = client.get("/api/v1/reports/nonsense/csv", headers=headers)
    assert bad.status_code == 400
