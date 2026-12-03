import os


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_customer_crud(client):
    headers = login(client)

    create_resp = client.post("/api/v1/customers", json={"name": "Ali Ahmadi", "phone": "09120000000", "email": "ali@example.com"}, headers=headers)
    assert create_resp.status_code == 200
    body = create_resp.json()
    assert body["success"] is True
    assert body["data"]["name"] == "Ali Ahmadi"
    customer_id = body["meta"]["id"]

    get_resp = client.get(f"/api/v1/customers/{customer_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["phone"] == "09120000000"

    list_resp = client.get("/api/v1/customers?search=Ali", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["meta"]["total"] == 1

    update_resp = client.patch(f"/api/v1/customers/{customer_id}", json={"credit_limit": 500000}, headers=headers)
    assert update_resp.status_code == 200
    assert update_resp.json()["data"]["credit_limit"] == 500000

    delete_resp = client.delete(f"/api/v1/customers/{customer_id}", headers=headers)
    assert delete_resp.status_code == 200

    get_after = client.get(f"/api/v1/customers/{customer_id}", headers=headers)
    assert get_after.status_code == 404


def test_customer_statement_includes_invoice_payments(client):
    headers = login(client)
    customer_id = client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]
    supplier_id = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    cat_id = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    product_id = client.post(
        "/api/v1/products",
        json={"name": "P1", "category_id": cat_id, "sale_price": 100, "cost_price": 60},
        headers=headers,
    ).json()["meta"]["id"]
    client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier_id,
            "date": "2026-06-29T00:00:00",
            "items": [{"product_id": product_id, "quantity": 5, "unit_cost": 10}],
            "payment_method": "credit",
        },
        headers=headers,
    )

    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer_id,
            "date": "2026-06-30T00:00:00",
            "items": [{"product_id": product_id, "quantity": 1, "unit_price": 1000}],
            "payment_method": "credit",
        },
        headers=headers,
    )
    assert sale.status_code == 200
    invoice_id = sale.json()["meta"]["id"]

    pay = client.post(
        "/api/v1/payments",
        json={"reference_type": "SALE", "reference_id": invoice_id, "amount": 400, "method": "cash", "date": "2026-07-01T00:00:00"},
        headers=headers,
    )
    assert pay.status_code == 200

    statement = client.get(f"/api/v1/customers/{customer_id}/statement", headers=headers).json()["data"]
    assert statement["total_billed"] == 1000.0
    assert statement["total_paid"] == 400.0
    assert statement["payment_count"] == 1
    assert statement["outstanding_balance"] == 600.0


def test_customer_list_pagination(client):
    headers = login(client)
    for i in range(5):
        client.post("/api/v1/customers", json={"name": f"Customer {i}", "phone": f"0912000000{i}"}, headers=headers)

    resp = client.get("/api/v1/customers?page=2&page_size=2", headers=headers)
    assert resp.status_code == 200
    meta = resp.json()["meta"]
    assert meta["page"] == 2
    assert meta["page_size"] == 2
    assert meta["total"] >= 5
