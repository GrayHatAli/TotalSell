def _login(client) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMe123!"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def _seed(client, headers) -> tuple[int, int, int]:
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    product = client.post(
        "/api/v1/products",
        json={"name": "P1", "category_id": cat, "sale_price": 100, "cost_price": 60},
        headers=headers,
    ).json()["meta"]["id"]
    customer = client.post("/api/v1/customers", json={"name": "Acme"}, headers=headers).json()["meta"]["id"]
    supplier = client.post("/api/v1/suppliers", json={"name": "Supply Co"}, headers=headers).json()["meta"]["id"]
    return product, customer, supplier


def test_aging_buckets_outstanding_invoices_and_payments(client):
    headers = _login(client)
    product, customer, supplier = _seed(client, headers)

    purchase = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier,
            "date": "2026-01-01T00:00:00",
            "items": [{"product_id": product, "quantity": 10, "unit_cost": 50}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert purchase.status_code == 200
    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer,
            "date": "2026-01-01T00:00:00",
            "items": [{"product_id": product, "quantity": 2, "unit_price": 100}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert sale.status_code == 200
    sale_id = sale.json()["meta"]["id"]
    assert client.post(
        "/api/v1/payments",
        json={"reference_type": "SALE", "reference_id": sale_id, "amount": 50, "method": "cash", "date": "2026-02-01T00:00:00"},
        headers=headers,
    ).status_code == 200

    body = client.get("/api/v1/reports/aging?as_of=2026-06-01", headers=headers).json()["data"]

    receivable = body["receivable"]
    assert receivable["total"] == 150.0
    assert receivable["buckets"]["days_over_90"] == 150.0
    assert receivable["parties"][0]["name"] == "Acme"
    assert receivable["parties"][0]["days_over_90"] == 150.0

    payable = body["payable"]
    assert payable["total"] == 500.0
    assert payable["parties"][0]["name"] == "Supply Co"


def test_aging_skips_paid_invoices(client):
    headers = _login(client)
    product, customer, _supplier = _seed(client, headers)
    purchase = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": _supplier,
            "date": "2026-01-01T00:00:00",
            "items": [{"product_id": product, "quantity": 2, "unit_cost": 50}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert purchase.status_code == 200
    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer,
            "date": "2026-01-01T00:00:00",
            "items": [{"product_id": product, "quantity": 2, "unit_price": 100}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    )
    assert sale.status_code == 200

    receivable = client.get("/api/v1/reports/aging?as_of=2026-06-01", headers=headers).json()["data"]["receivable"]

    assert receivable["total"] == 0.0
    assert receivable["parties"] == []


def test_aging_rejects_an_invalid_as_of(client):
    headers = _login(client)
    assert client.get("/api/v1/reports/aging?as_of=nope", headers=headers).status_code == 400


def test_aging_subtracts_returns_and_ignores_later_payments(client):
    headers = _login(client)
    product, customer, supplier = _seed(client, headers)
    assert client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier,
            "date": "2026-01-01T00:00:00",
            "items": [{"product_id": product, "quantity": 10, "unit_cost": 50}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    ).status_code == 200
    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer,
            "date": "2026-01-01T00:00:00",
            "items": [{"product_id": product, "quantity": 2, "unit_price": 100}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert sale.status_code == 200
    sale_id = sale.json()["meta"]["id"]
    assert client.post(
        f"/api/v1/sale-invoices/{sale_id}/returns",
        json={"date": "2026-02-01T00:00:00", "items": [{"product_id": product, "quantity": 1}]},
        headers=headers,
    ).status_code == 200
    assert client.post(
        "/api/v1/payments",
        json={"reference_type": "SALE", "reference_id": sale_id, "amount": 50, "method": "cash", "date": "2026-04-01T00:00:00"},
        headers=headers,
    ).status_code == 200

    # 200 invoice - 100 return; the April payment is not part of March yet.
    march = client.get("/api/v1/reports/aging?as_of=2026-03-01", headers=headers).json()["data"]["receivable"]
    assert march["total"] == 100.0

    # Once the April payment is on or before as_of, it reduces the balance.
    may = client.get("/api/v1/reports/aging?as_of=2026-05-01", headers=headers).json()["data"]["receivable"]
    assert may["total"] == 50.0


def test_inventory_report_values_stock_from_lots(client):
    headers = _login(client)
    product, _customer, supplier = _seed(client, headers)
    purchase = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier,
            "date": "2026-01-01T00:00:00",
            "items": [{"product_id": product, "quantity": 5, "unit_cost": 60}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert purchase.status_code == 200

    report = client.get("/api/v1/reports/inventory", headers=headers).json()["data"]

    item = next(row for row in report["items"] if row["product_id"] == product)
    assert item["stock"] == 5.0
    assert item["stock_value"] == 300.0
    assert report["total_stock_value"] == 300.0
    assert len(item["lots"]) == 1
    lot = item["lots"][0]
    assert lot["source_type"] == "PURCHASE_INVOICE"
    assert lot["received_quantity"] == 5.0
    assert lot["remaining_quantity"] == 5.0
    assert lot["unit_cost"] == 60.0
