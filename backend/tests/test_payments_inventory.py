import os
from datetime import UTC, datetime, timedelta


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _seed_stock(client, headers, product_id, supplier_id, quantity=5):
    purchase_payload = {
        "supplier_id": supplier_id,
        "date": "2026-06-29T00:00:00",
        "items": [{"product_id": product_id, "quantity": quantity, "unit_cost": 50000}],
        "payment_method": "credit",
        "payment_status": "unpaid",
    }
    resp = client.post("/api/v1/purchase-invoices", json=purchase_payload, headers=headers)
    assert resp.status_code == 200


def test_payment_crud(client):
    headers = login(client)
    cat_id, product_id = _seed_product(client, headers)
    customer_id = _seed_customer(client, headers)
    supplier_id = _seed_supplier(client, headers)
    _seed_stock(client, headers, product_id, supplier_id)

    sale_payload = {
        "customer_id": customer_id,
        "date": "2026-06-30T00:00:00",
        "items": [{"product_id": product_id, "quantity": 1, "unit_price": 100000}],
        "payment_method": "credit",
        "payment_status": "unpaid",
    }
    sale_resp = client.post("/api/v1/sale-invoices", json=sale_payload, headers=headers)
    inv_id = sale_resp.json()["meta"]["id"]

    payment_payload = {
        "reference_type": "SALE",
        "reference_id": inv_id,
        "amount": 50000,
        "method": "cash",
        "date": "2026-06-30T00:00:00",
    }
    pay_resp = client.post("/api/v1/payments", json=payment_payload, headers=headers)
    assert pay_resp.status_code == 200
    assert pay_resp.json()["data"]["amount"] == 50000


def test_expiry_report_lists_expired_and_soon_lots(client):
    headers = login(client)
    _, product_id = _seed_product(client, headers)
    supplier_id = _seed_supplier(client, headers)
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)

    def day(offset):
        return (today + timedelta(days=offset)).date().isoformat()

    resp = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier_id,
            "date": "2026-06-29T00:00:00",
            "items": [
                {"product_id": product_id, "quantity": 2, "unit_cost": 10, "batch_number": "OLD", "expiry_date": day(-3)},
                {"product_id": product_id, "quantity": 3, "unit_cost": 10, "batch_number": "SOON", "expiry_date": day(5)},
                {"product_id": product_id, "quantity": 4, "unit_cost": 10, "batch_number": "LATER", "expiry_date": day(40)},
                {"product_id": product_id, "quantity": 5, "unit_cost": 10, "batch_number": "NONE"},
            ],
        },
        headers=headers,
    )
    assert resp.status_code == 200

    data = client.get("/api/v1/reports/expiry?days=30", headers=headers).json()["data"]

    assert [row["batch_number"] for row in data["items"]] == ["OLD", "SOON"]
    old, soon = data["items"]
    assert old["expired"] is True and old["days_left"] == -3
    assert soon["expired"] is False and soon["days_left"] == 5
    assert data["expired_count"] == 1
    assert data["expiring_count"] == 1


def test_inventory_movements_list(client):
    headers = login(client)
    cat_id, product_id = _seed_product(client, headers)
    customer_id = _seed_customer(client, headers)
    supplier_id = _seed_supplier(client, headers)
    _seed_stock(client, headers, product_id, supplier_id)

    sale_payload = {
        "customer_id": customer_id,
        "date": "2026-06-30T00:00:00",
        "items": [{"product_id": product_id, "quantity": 1, "unit_price": 100000}],
        "payment_method": "cash",
        "payment_status": "paid",
    }
    sale_resp = client.post("/api/v1/sale-invoices", json=sale_payload, headers=headers)
    invoice_id = sale_resp.json()["meta"]["id"]

    mov_resp = client.get(f"/api/v1/inventory-movements?product_id={product_id}", headers=headers)
    assert mov_resp.status_code == 200
    assert mov_resp.json()["meta"]["total"] >= 1

    # The invoice detail view needs exactly this invoice's stock effect.
    filtered = client.get(
        f"/api/v1/inventory-movements?reference_type=SALE_INVOICE&reference_id={invoice_id}",
        headers=headers,
    )
    assert filtered.status_code == 200
    assert filtered.json()["meta"]["total"] == 1
    assert filtered.json()["data"][0]["movement_type"] == "OUT"
    other = client.get(
        f"/api/v1/inventory-movements?reference_type=SALE_INVOICE&reference_id={invoice_id + 1}",
        headers=headers,
    )
    assert other.json()["meta"]["total"] == 0

    # ...and the journal lines posted by that invoice.
    ledger = client.get(
        f"/api/v1/accounting/journal-entries?reference_type=SALE_INVOICE&reference_id={invoice_id}",
        headers=headers,
    )
    assert ledger.status_code == 200
    lines = ledger.json()["data"]
    assert lines
    assert all(line["reference_type"] == "SALE_INVOICE" and line["reference_id"] == invoice_id for line in lines)
    assert sum(line["debit"] for line in lines) == sum(line["credit"] for line in lines)


def test_cash_sale_cannot_be_paid_twice(client):
    headers = login(client)
    _, product_id = _seed_product(client, headers)
    customer_id = _seed_customer(client, headers)
    supplier_id = _seed_supplier(client, headers)
    _seed_stock(client, headers, product_id, supplier_id)

    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer_id,
            "date": "2026-06-30T00:00:00",
            "items": [{"product_id": product_id, "quantity": 1, "unit_price": 1000}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    )
    assert sale.status_code == 200
    invoice_id = sale.json()["meta"]["id"]

    pay = client.post(
        "/api/v1/payments",
        json={
            "reference_type": "SALE",
            "reference_id": invoice_id,
            "amount": 1000,
            "method": "cash",
            "date": "2026-07-01T00:00:00",
        },
        headers=headers,
    )
    assert pay.status_code == 422


def test_adjustment_uses_lots_and_posts_journal(client):
    headers = login(client)
    _, product_id = _seed_product(client, headers)
    customer_id = _seed_customer(client, headers)
    supplier_id = _seed_supplier(client, headers)
    _seed_stock(client, headers, product_id, supplier_id, quantity=10)  # 50,000 each

    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer_id,
            "date": "2026-06-30T00:00:00",
            "items": [{"product_id": product_id, "quantity": 3, "unit_price": 1000}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    )
    assert sale.status_code == 200

    adjust = client.post(
        "/api/v1/inventory-movements/adjustments",
        json={"product_id": product_id, "quantity": 2, "reason": "Damaged stock"},
        headers=headers,
    )
    assert adjust.status_code == 200
    # The movement records what the lots actually cost, not a typed value.
    assert adjust.json()["data"]["unit_cost"] == 50000.0

    # 10 bought - 3 sold - 2 adjusted = 5 on hand, from the lots.
    report = client.get("/api/v1/reports/inventory", headers=headers).json()["data"]
    row = next(item for item in report["items"] if item["product_id"] == product_id)
    assert row["stock"] == 5.0

    detail = client.get(f"/api/v1/products/{product_id}/inventory", headers=headers).json()["data"]
    assert detail["stock_levels"]["on_hand"] == 5.0
    assert len(detail["lots"]) == 1
    assert detail["lots"][0]["remaining_quantity"] == 5.0
    assert detail["lots"][0]["unit_cost"] == 50000.0

    ledger = client.get("/api/v1/accounting/general-ledger", headers=headers).json()["data"]
    lines = [line for line in ledger if line["reference_type"] == "INVENTORY_ADJUSTMENT"]
    assert sum(line["debit"] for line in lines) == 100000.0  # 2 x 50,000
    assert sum(line["credit"] for line in lines) == 100000.0

    sheet = client.get("/api/v1/accounting/balance-sheet?date=2026-12-31", headers=headers).json()["data"]
    assert sheet["is_balanced"] is True


def test_adjustment_beyond_stock_is_422(client):
    headers = login(client)
    _, product_id = _seed_product(client, headers)
    supplier_id = _seed_supplier(client, headers)
    _seed_stock(client, headers, product_id, supplier_id, quantity=2)

    adjust = client.post(
        "/api/v1/inventory-movements/adjustments",
        json={"product_id": product_id, "quantity": 3, "reason": "Damaged stock"},
        headers=headers,
    )
    assert adjust.status_code == 422


def test_purchase_lines_create_lots_with_batch_and_expiry(client):
    headers = login(client)
    _, product_id = _seed_product(client, headers)
    supplier_id = _seed_supplier(client, headers)

    resp = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier_id,
            "date": "2026-06-29T00:00:00",
            "items": [
                {"product_id": product_id, "quantity": 4, "unit_cost": 50000, "batch_number": "B-1", "expiry_date": "2027-03-01"},
                {"product_id": product_id, "quantity": 6, "unit_cost": 55000, "batch_number": "B-2", "expiry_date": "2027-06-01"},
            ],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert resp.status_code == 200
    invoice_id = resp.json()["meta"]["id"]

    invoice = client.get(f"/api/v1/purchase-invoices/{invoice_id}", headers=headers).json()["data"]
    assert [(i["batch_number"], i["expiry_date"].startswith("2027")) for i in invoice["items"]] == [("B-1", True), ("B-2", True)]

    detail = client.get(f"/api/v1/products/{product_id}/inventory", headers=headers).json()["data"]
    lots = detail["lots"]
    assert len(lots) == 2
    by_batch = {lot["batch_number"]: lot for lot in lots}
    assert by_batch["B-1"]["remaining_quantity"] == 4.0
    assert by_batch["B-1"]["expiry_date"].startswith("2027-03-01")
    assert by_batch["B-2"]["remaining_quantity"] == 6.0
    assert by_batch["B-2"]["expiry_date"].startswith("2027-06-01")

    report = client.get("/api/v1/reports/inventory", headers=headers).json()["data"]
    row = next(item for item in report["items"] if item["product_id"] == product_id)
    assert {lot["batch_number"] for lot in row["lots"]} == {"B-1", "B-2"}
    assert all(lot["expiry_date"] for lot in row["lots"])

    sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "date": "2026-06-30T00:00:00",
            "items": [{"product_id": product_id, "quantity": 5, "unit_price": 100}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    )
    assert sale.status_code == 200
    sale_id = sale.json()["meta"]["id"]
    sale_detail = client.get(f"/api/v1/sale-invoices/{sale_id}", headers=headers).json()["data"]
    sold_lots = sale_detail["items"][0]["lots"]
    assert {lot["batch_number"] for lot in sold_lots} == {"B-1", "B-2"}


def _seed_supplier(client, headers):
    return client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]


def _seed_product(client, headers):
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    return cat, client.post("/api/v1/products", json={"name": "P1", "category_id": cat, "sale_price": 100, "cost_price": 60}, headers=headers).json()["meta"]["id"]


def _seed_customer(client, headers):
    return client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]
