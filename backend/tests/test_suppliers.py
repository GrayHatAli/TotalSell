import os


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def test_supplier_crud(client):
    headers = login(client)

    create_resp = client.post("/api/v1/suppliers", json={"name": "Tehran Electronics", "phone": "02112345678", "tax_id": "TAX-123"}, headers=headers)
    assert create_resp.status_code == 200
    body = create_resp.json()
    assert body["success"] is True
    supplier_id = body["meta"]["id"]

    get_resp = client.get(f"/api/v1/suppliers/{supplier_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["tax_id"] == "TAX-123"

    update_resp = client.patch(f"/api/v1/suppliers/{supplier_id}", json={"payment_terms": "Net 30"}, headers=headers)
    assert update_resp.status_code == 200
    assert update_resp.json()["data"]["payment_terms"] == "Net 30"

    delete_resp = client.delete(f"/api/v1/suppliers/{supplier_id}", headers=headers)
    assert delete_resp.status_code == 200

    get_after = client.get(f"/api/v1/suppliers/{supplier_id}", headers=headers)
    assert get_after.status_code == 404


def test_supplier_statement_includes_invoice_payments(client):
    headers = login(client)
    supplier_id = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    cat_id = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    product_id = client.post(
        "/api/v1/products",
        json={"name": "P1", "category_id": cat_id, "sale_price": 100, "cost_price": 60},
        headers=headers,
    ).json()["meta"]["id"]

    purchase = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier_id,
            "date": "2026-06-30T00:00:00",
            "items": [{"product_id": product_id, "quantity": 1, "unit_cost": 1000}],
            "payment_method": "credit",
        },
        headers=headers,
    )
    assert purchase.status_code == 200
    invoice_id = purchase.json()["meta"]["id"]

    pay = client.post(
        "/api/v1/payments",
        json={"reference_type": "PURCHASE", "reference_id": invoice_id, "amount": 400, "method": "cash", "date": "2026-07-01T00:00:00"},
        headers=headers,
    )
    assert pay.status_code == 200

    statement = client.get(f"/api/v1/suppliers/{supplier_id}/statement", headers=headers).json()["data"]
    assert statement["total_billed"] == 1000.0
    assert statement["total_paid"] == 400.0
    assert statement["payment_count"] == 1
    assert statement["outstanding_balance"] == 600.0


def test_supplier_bank_accounts_and_payment_link(client):
    headers = login(client)
    created = client.post(
        "/api/v1/suppliers",
        json={"name": "Card Supplier", "bank_accounts": [{"name": "Card 1", "card_number": "6037-0001"}]},
        headers=headers,
    )
    assert created.status_code == 200
    supplier_id = created.json()["meta"]["id"]
    accounts = created.json()["data"]["bank_accounts"]
    assert len(accounts) == 1
    assert accounts[0]["card_number"] == "6037-0001"
    account_id = accounts[0]["id"]

    other_id = client.post("/api/v1/suppliers", json={"name": "Other Supplier"}, headers=headers).json()["meta"]["id"]
    other_acc = client.post(
        "/api/v1/supplier-bank-accounts",
        json={"supplier_id": other_id, "name": "Other Card"},
        headers=headers,
    ).json()["data"]["id"]

    # A null name must not reach the NOT NULL column.
    assert client.patch(f"/api/v1/supplier-bank-accounts/{account_id}", json={"name": None}, headers=headers).status_code == 422
    renamed = client.patch(f"/api/v1/supplier-bank-accounts/{account_id}", json={"name": "Card 1b"}, headers=headers)
    assert renamed.status_code == 200
    assert renamed.json()["data"]["name"] == "Card 1b"

    product_id = client.post(
        "/api/v1/products",
        json={"name": "Linked Product", "sale_price": 100, "cost_price": 60},
        headers=headers,
    ).json()["meta"]["id"]
    invoice_id = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier_id,
            "date": "2026-06-30T00:00:00",
            "items": [{"product_id": product_id, "quantity": 1, "unit_cost": 1000}],
            "payment_method": "credit",
        },
        headers=headers,
    ).json()["meta"]["id"]

    wrong = client.post(
        "/api/v1/payments",
        json={"reference_type": "PURCHASE", "reference_id": invoice_id, "amount": 100, "method": "bank", "supplier_bank_account_id": other_acc, "date": "2026-07-01T00:00:00"},
        headers=headers,
    )
    assert wrong.status_code == 422

    paid = client.post(
        "/api/v1/payments",
        json={"reference_type": "PURCHASE", "reference_id": invoice_id, "amount": 400, "method": "bank", "supplier_bank_account_id": account_id, "date": "2026-07-01T00:00:00"},
        headers=headers,
    )
    assert paid.status_code == 200
    assert paid.json()["data"]["supplier_bank_account_id"] == account_id

    listed = client.get(f"/api/v1/supplier-bank-accounts?supplier_id={supplier_id}", headers=headers).json()["data"]
    assert [a["supplier_name"] for a in listed] == ["Card Supplier"]

    assert client.delete(f"/api/v1/supplier-bank-accounts/{account_id}", headers=headers).status_code == 200
    after = client.get(f"/api/v1/suppliers/{supplier_id}", headers=headers).json()["data"]["bank_accounts"]
    assert after == []


def test_supplier_list_search(client):
    headers = login(client)
    client.post("/api/v1/suppliers", json={"name": "Tehran Electronics", "phone": "02112345678"}, headers=headers)
    client.post("/api/v1/suppliers", json={"name": "Mashhad Parts", "phone": "05112345678"}, headers=headers)

    resp = client.get("/api/v1/suppliers?search=Tehran", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["meta"]["total"] == 1
