import os


def login(client, email: str | None = None, password: str | None = None):
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": email or os.environ["ADMIN_EMAIL"],
            "password": password or os.environ["ADMIN_PASSWORD"],
        },
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _seed_product(client, headers):
    return client.post(
        "/api/v1/products",
        json={"name": "P1", "sale_price": 100, "cost_price": 60},
        headers=headers,
    ).json()["meta"]["id"]


def _seed_supplier(client, headers):
    return client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]


def _seed_customer(client, headers):
    return client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]


def _stock(client, headers, product_id):
    report = client.get("/api/v1/reports/inventory", headers=headers).json()["data"]
    row = next(item for item in report["items"] if item["product_id"] == product_id)
    return row["stock"]


def test_inventory_settings_control_automatic_transfers(client):
    headers = login(client)
    product_id = _seed_product(client, headers)
    supplier_id = _seed_supplier(client, headers)
    customer_id = _seed_customer(client, headers)

    settings = client.get("/api/v1/business-profile/inventory-settings", headers=headers).json()["data"]
    assert settings == {
        "auto_stock_in_from_purchases": True,
        "auto_stock_out_from_sales": True,
        "auto_stock_in_from_sale_returns": True,
        "auto_stock_out_from_purchase_returns": True,
    }

    # Turn all switches off: documents still move stock but create no transfer.
    saved = client.put(
        "/api/v1/business-profile/inventory-settings",
        json={
            "auto_stock_in_from_purchases": False,
            "auto_stock_out_from_sales": False,
            "auto_stock_in_from_sale_returns": False,
            "auto_stock_out_from_purchase_returns": False,
        },
        headers=headers,
    )
    assert saved.status_code == 200
    assert saved.json()["data"]["auto_stock_in_from_purchases"] is False

    purchase = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier_id,
            "date": "2026-06-29",
            "items": [{"product_id": product_id, "quantity": 5, "unit_cost": 50000}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert purchase.status_code == 200
    assert client.get("/api/v1/stock-transfers", headers=headers).json()["meta"]["total"] == 0
    assert _stock(client, headers, product_id) == 5.0

    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer_id,
            "date": "2026-06-30",
            "items": [{"product_id": product_id, "quantity": 1, "unit_price": 100000}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    )
    assert sale.status_code == 200
    assert client.get("/api/v1/stock-transfers", headers=headers).json()["meta"]["total"] == 0

    # Entry on, exit off: only the purchase invoice creates a transfer.
    client.put(
        "/api/v1/business-profile/inventory-settings",
        json={
            "auto_stock_in_from_purchases": True,
            "auto_stock_out_from_sales": False,
            "auto_stock_in_from_sale_returns": False,
            "auto_stock_out_from_purchase_returns": False,
        },
        headers=headers,
    )
    client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier_id,
            "date": "2026-06-29",
            "items": [{"product_id": product_id, "quantity": 2, "unit_cost": 40000}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    transfers = client.get("/api/v1/stock-transfers", headers=headers).json()["data"]
    assert len(transfers) == 1
    assert transfers[0]["transfer_type"] == "IN"
    assert transfers[0]["source_type"] == "PURCHASE_INVOICE"
    assert transfers[0]["items"][0]["product_name"] == "P1"


def test_warehouse_crud_and_manual_transfers(client):
    headers = login(client)
    product_id = _seed_product(client, headers)

    created = client.post(
        "/api/v1/warehouses",
        json={"name": "Main Store", "code": "W1", "address": "Street 1"},
        headers=headers,
    )
    assert created.status_code == 200
    warehouse_id = created.json()["meta"]["id"]
    renamed = client.patch(
        f"/api/v1/warehouses/{warehouse_id}",
        json={"name": "Main Store 2"},
        headers=headers,
    )
    assert renamed.status_code == 200
    assert renamed.json()["data"]["name"] == "Main Store 2"
    listed = client.get("/api/v1/warehouses", headers=headers).json()["data"]
    assert [w["name"] for w in listed] == ["Main Store 2"]

    entry = client.post(
        "/api/v1/stock-transfers",
        json={
            "transfer_type": "IN",
            "warehouse_id": warehouse_id,
            "date": "2026-06-29",
            "note": "Opening stock",
            "items": [{"product_id": product_id, "quantity": 10, "unit_cost": 5000}],
        },
        headers=headers,
    )
    assert entry.status_code == 200, entry.text
    entry_data = entry.json()["data"]
    assert entry_data["number"].startswith("WT-IN-")
    assert _stock(client, headers, product_id) == 10.0

    # Editing the entry transfer replaces its stock effect and reverses the journal.
    edited = client.put(
        f"/api/v1/stock-transfers/{entry_data['id']}",
        json={
            "date": "2026-06-29",
            "items": [{"product_id": product_id, "quantity": 8, "unit_cost": 5000}],
        },
        headers=headers,
    )
    assert edited.status_code == 200, edited.text
    assert _stock(client, headers, product_id) == 8.0

    exit_resp = client.post(
        "/api/v1/stock-transfers",
        json={
            "transfer_type": "OUT",
            "warehouse_id": warehouse_id,
            "date": "2026-06-30",
            "note": "Damaged",
            "items": [{"product_id": product_id, "quantity": 3}],
        },
        headers=headers,
    )
    assert exit_resp.status_code == 200, exit_resp.text
    exit_data = exit_resp.json()["data"]
    assert exit_data["number"].startswith("WT-OUT-")
    assert exit_data["items"][0]["unit_cost"] == 5000.0
    assert _stock(client, headers, product_id) == 5.0

    # An exit beyond stock is rejected.
    too_much = client.post(
        "/api/v1/stock-transfers",
        json={
            "transfer_type": "OUT",
            "date": "2026-06-30",
            "items": [{"product_id": product_id, "quantity": 99}],
        },
        headers=headers,
    )
    assert too_much.status_code == 422

    # The books stay balanced.
    sheet = client.get("/api/v1/accounting/balance-sheet?date=2026-12-31", headers=headers).json()["data"]
    assert sheet["is_balanced"] is True

    # Deleting the exit restores the stock.
    deleted = client.delete(f"/api/v1/stock-transfers/{exit_data['id']}", headers=headers)
    assert deleted.status_code == 200
    assert _stock(client, headers, product_id) == 8.0

    # A warehouse used by a transfer cannot be deleted.
    blocked = client.delete(f"/api/v1/warehouses/{warehouse_id}", headers=headers)
    assert blocked.status_code == 422


def test_staff_cannot_create_transfers(client):
    admin = login(client)
    product_id = _seed_product(client, admin)
    client.post(
        "/api/v1/auth/users",
        json={"email": "staff@example.com", "password": "StaffPass123!"},
        headers=admin,
    )
    staff = login(client, "staff@example.com", "StaffPass123!")
    resp = client.post(
        "/api/v1/stock-transfers",
        json={
            "transfer_type": "IN",
            "date": "2026-06-29",
            "items": [{"product_id": product_id, "quantity": 1, "unit_cost": 10}],
        },
        headers=staff,
    )
    assert resp.status_code == 403
    assert client.get("/api/v1/business-profile/inventory-settings", headers=staff).status_code == 403


def test_returns_create_linked_automatic_transfers(client):
    headers = login(client)
    product_id = _seed_product(client, headers)
    supplier_id = _seed_supplier(client, headers)
    customer_id = _seed_customer(client, headers)

    purchase = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier_id,
            "date": "2026-06-29",
            "items": [{"product_id": product_id, "quantity": 5, "unit_cost": 50000}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert purchase.status_code == 200, purchase.text
    purchase_number = purchase.json()["data"]["number"]
    purchase_id = purchase.json()["meta"]["id"]

    purchase_return = client.post(
        f"/api/v1/purchase-invoices/{purchase_id}/returns",
        json={
            "date": "2026-06-30",
            "reason": "Damaged",
            "items": [{"product_id": product_id, "quantity": 2}],
        },
        headers=headers,
    )
    assert purchase_return.status_code == 200, purchase_return.text
    pr_data = purchase_return.json()["data"]

    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer_id,
            "date": "2026-06-30",
            "items": [{"product_id": product_id, "quantity": 3, "unit_price": 100000}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    )
    assert sale.status_code == 200, sale.text
    sale_number = sale.json()["data"]["number"]
    sale_id = sale.json()["meta"]["id"]

    sale_return = client.post(
        f"/api/v1/sale-invoices/{sale_id}/returns",
        json={
            "date": "2026-07-01",
            "reason": "Not needed",
            "items": [{"product_id": product_id, "quantity": 1}],
        },
        headers=headers,
    )
    assert sale_return.status_code == 200, sale_return.text
    sr_data = sale_return.json()["data"]

    transfers = client.get("/api/v1/stock-transfers?page_size=100", headers=headers).json()["data"]
    by_source = {(t["source_type"], t["source_id"]): t for t in transfers}

    pr_transfer = by_source[("PURCHASE_RETURN", pr_data["id"])]
    assert pr_transfer["transfer_type"] == "OUT"
    assert pr_transfer["reference_number"] == purchase_number
    assert pr_transfer["number"].startswith("WT-OUT-")
    assert pr_transfer["note"] == f"Purchase return {pr_data['number']}"
    assert pr_transfer["items"][0]["quantity"] == 2.0

    sr_transfer = by_source[("SALE_RETURN", sr_data["id"])]
    assert sr_transfer["transfer_type"] == "IN"
    assert sr_transfer["reference_number"] == sale_number
    assert sr_transfer["number"].startswith("WT-IN-")
    assert sr_transfer["note"] == f"Sale return {sr_data['number']}"
    assert sr_transfer["items"][0]["quantity"] == 1.0

    # Automatic return transfers cannot be deleted like manual ones.
    assert client.delete(f"/api/v1/stock-transfers/{sr_transfer['id']}", headers=headers).status_code == 422

    # Return settings switch the automatic transfers off independently.
    saved = client.put(
        "/api/v1/business-profile/inventory-settings",
        json={
            "auto_stock_in_from_purchases": True,
            "auto_stock_out_from_sales": True,
            "auto_stock_in_from_sale_returns": False,
            "auto_stock_out_from_purchase_returns": False,
        },
        headers=headers,
    )
    assert saved.status_code == 200, saved.text
    before = client.get("/api/v1/stock-transfers", headers=headers).json()["meta"]["total"]

    client.post(
        f"/api/v1/purchase-invoices/{purchase_id}/returns",
        json={"date": "2026-07-02", "items": [{"product_id": product_id, "quantity": 1}]},
        headers=headers,
    )
    client.post(
        f"/api/v1/sale-invoices/{sale_id}/returns",
        json={"date": "2026-07-02", "items": [{"product_id": product_id, "quantity": 1}]},
        headers=headers,
    )
    after = client.get("/api/v1/stock-transfers", headers=headers).json()["meta"]["total"]
    assert after == before
