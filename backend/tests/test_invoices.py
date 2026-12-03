import os
from datetime import datetime

from app.database import SessionLocal
from app.models.sale import SaleInvoice, SaleItem


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _seed_product(client, headers):
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    return cat, client.post("/api/v1/products", json={"name": "P1", "category_id": cat, "sale_price": 100, "cost_price": 60}, headers=headers).json()["meta"]["id"]


def _seed_supplier(client, headers):
    return client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]


def _seed_customer(client, headers):
    return client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]


def test_purchase_invoice_cascade(client):
    headers = login(client)
    cat_id, product_id = _seed_product(client, headers)
    supplier_id = _seed_supplier(client, headers)

    payload = {
        "supplier_id": supplier_id,
        "date": "2026-06-30T00:00:00",
        "items": [{"product_id": product_id, "quantity": 5, "unit_cost": 50000, "tax_pct": 9}],
        "payment_method": "credit",
        "payment_status": "unpaid",
    }
    resp = client.post("/api/v1/purchase-invoices", json=payload, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["number"].startswith("INV-P")
    assert body["data"]["total"] > 0

    inv_id = body["meta"]["id"]
    get_resp = client.get(f"/api/v1/purchase-invoices/{inv_id}", headers=headers)
    assert get_resp.status_code == 200
    assert len(get_resp.json()["data"]["items"]) == 1


def test_sale_invoice_cascade(client):
    headers = login(client)
    cat_id, product_id = _seed_product(client, headers)
    customer_id = _seed_customer(client, headers)
    supplier_id = _seed_supplier(client, headers)

    # Physical products must have stock before a sale can post.
    purchase_payload = {
        "supplier_id": supplier_id,
        "date": "2026-06-29T00:00:00",
        "items": [{"product_id": product_id, "quantity": 5, "unit_cost": 50000}],
        "payment_method": "credit",
        "payment_status": "unpaid",
    }
    purchase_resp = client.post("/api/v1/purchase-invoices", json=purchase_payload, headers=headers)
    assert purchase_resp.status_code == 200

    payload = {
        "customer_id": customer_id,
        "date": "2026-06-30T00:00:00",
        "items": [{"product_id": product_id, "quantity": 2, "unit_price": 100000, "tax_pct": 9}],
        "payment_method": "cash",
        "payment_status": "paid",
    }
    resp = client.post("/api/v1/sale-invoices", json=payload, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["number"].startswith("INV-S")

    inv_id = body["meta"]["id"]
    get_resp = client.get(f"/api/v1/sale-invoices/{inv_id}", headers=headers)
    assert get_resp.status_code == 200
    assert len(get_resp.json()["data"]["items"]) == 1


def test_header_tax_applies_when_lines_are_untaxed(client):
    headers = login(client)
    _, product_id = _seed_product(client, headers)
    supplier_id = _seed_supplier(client, headers)
    customer_id = _seed_customer(client, headers)

    purchase_resp = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier_id,
            "date": "2026-06-29T00:00:00",
            "items": [{"product_id": product_id, "quantity": 5, "unit_cost": 100}],
            "tax_pct": 9,
            "payment_method": "credit",
        },
        headers=headers,
    )
    assert purchase_resp.status_code == 200
    assert purchase_resp.json()["data"]["total"] == 545.0  # 500 + 9%

    sale_resp = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer_id,
            "date": "2026-06-30T00:00:00",
            "items": [{"product_id": product_id, "quantity": 1, "unit_price": 1000}],
            "tax_pct": 9,
            "payment_method": "cash",
        },
        headers=headers,
    )
    assert sale_resp.status_code == 200
    assert sale_resp.json()["data"]["total"] == 1090.0


def test_line_tax_wins_over_header_tax(client):
    headers = login(client)
    _, product_id = _seed_product(client, headers)
    supplier_id = _seed_supplier(client, headers)
    customer_id = _seed_customer(client, headers)
    client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier_id,
            "date": "2026-06-29T00:00:00",
            "items": [{"product_id": product_id, "quantity": 2, "unit_cost": 100}],
            "payment_method": "credit",
        },
        headers=headers,
    )

    resp = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer_id,
            "date": "2026-06-30T00:00:00",
            "items": [{"product_id": product_id, "quantity": 1, "unit_price": 1000, "tax_pct": 9}],
            "tax_pct": 9,
            "payment_method": "cash",
        },
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["total"] == 1090.0  # not 1188.10 (double tax)


def test_discounted_sale_return_credits_net_amount(client):
    headers = login(client)
    _, product_id = _seed_product(client, headers)
    supplier_id = _seed_supplier(client, headers)
    customer_id = _seed_customer(client, headers)
    client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier_id,
            "date": "2026-06-29T00:00:00",
            "items": [{"product_id": product_id, "quantity": 5, "unit_cost": 100}],
            "payment_method": "credit",
        },
        headers=headers,
    )

    sale_resp = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": customer_id,
            "date": "2026-06-30T00:00:00",
            "items": [{"product_id": product_id, "quantity": 2, "unit_price": 1000, "discount_pct": 5}],
            "discount_pct": 10,
            "payment_method": "credit",
        },
        headers=headers,
    )
    assert sale_resp.status_code == 200
    assert sale_resp.json()["data"]["total"] == 1710.0  # 2000 - 5% - 10%
    invoice_id = sale_resp.json()["meta"]["id"]

    ret_resp = client.post(
        f"/api/v1/sale-invoices/{invoice_id}/returns",
        json={"items": [{"product_id": product_id, "quantity": 2}]},
        headers=headers,
    )
    assert ret_resp.status_code == 200
    assert ret_resp.json()["data"]["total"] == 1710.0  # not the 2000 list price


def test_sale_return_does_not_credit_uncollected_header_tax(client):
    """Invoices posted before the header-tax fix stored tax_pct but no tax; a
    return must not refund tax the customer never paid."""
    headers = login(client)
    _, product_id = _seed_product(client, headers)
    customer_id = _seed_customer(client, headers)

    with SessionLocal() as db:
        invoice = SaleInvoice(
            number="INV-S-LEGACY",
            customer_id=customer_id,
            date=datetime(2026, 6, 30),
            tax_pct=9,
            tax_amount=0,
            subtotal=1000,
            total=1000,
            payment_method="credit",
        )
        db.add(invoice)
        db.flush()
        db.add(
            SaleItem(
                invoice_id=invoice.id,
                product_id=product_id,
                quantity=1,
                unit_price=1000,
                tax_pct=0,
                line_total=1000,
            )
        )
        db.commit()
        invoice_id = invoice.id

    ret_resp = client.post(
        f"/api/v1/sale-invoices/{invoice_id}/returns",
        json={"items": [{"product_id": product_id, "quantity": 1}]},
        headers=headers,
    )
    assert ret_resp.status_code == 200
    assert ret_resp.json()["data"]["total"] == 1000.0
