import os


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _tax_summary(client, headers, start: str, end: str) -> dict:
    resp = client.get(f"/api/v1/reports/tax-summary?from_date={start}&to_date={end}", headers=headers)
    assert resp.status_code == 200
    return resp.json()["data"]


def _seed_tax(client, headers) -> dict:
    """Taxed purchase, taxed cash sale, and a return of one sold unit."""
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    prod = client.post(
        "/api/v1/products",
        json={"name": "P1", "category_id": cat, "sale_price": 100, "cost_price": 100},
        headers=headers,
    ).json()["meta"]["id"]
    sup = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    cust = client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]

    purchase = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": sup,
            "date": "2026-02-10T00:00:00",
            "items": [{"product_id": prod, "quantity": 5, "unit_cost": 100, "tax_pct": 9}],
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
            "items": [{"product_id": prod, "quantity": 2, "unit_price": 100, "tax_pct": 9}],
            "payment_method": "cash",
            "payment_status": "paid",
        },
        headers=headers,
    )
    assert sale.status_code == 200
    sale_id = sale.json()["meta"]["id"]

    returned = client.post(
        f"/api/v1/sale-invoices/{sale_id}/returns",
        json={"items": [{"product_id": prod, "quantity": 1}]},
        headers=headers,
    )
    assert returned.status_code == 200

    return {
        "purchase_tax": client.get(f"/api/v1/purchase-invoices/1", headers=headers).json()["data"]["tax_amount"],
        "sale_tax": client.get(f"/api/v1/sale-invoices/{sale_id}", headers=headers).json()["data"]["tax_amount"],
        "return_tax": returned.json()["data"]["tax_amount"],
    }


def test_tax_summary_reconciles_with_the_invoices(client):
    headers = login(client)
    expected = _seed_tax(client, headers)

    report = _tax_summary(client, headers, "2026-01-01", "2026-12-31")

    assert report["tax_paid"] == expected["purchase_tax"]
    assert report["tax_collected"] == expected["sale_tax"] - expected["return_tax"]
    assert report["net_payable"] == report["tax_collected"] - report["tax_paid"]

    accounts = {row["code"]: row for row in report["accounts"]}
    assert accounts["2120"]["credit"] == expected["sale_tax"]
    assert accounts["2120"]["debit"] == expected["return_tax"]
    assert accounts["1150"]["debit"] == expected["purchase_tax"]


def test_tax_summary_is_empty_outside_the_postings(client):
    headers = login(client)
    _seed_tax(client, headers)

    report = _tax_summary(client, headers, "2027-01-01", "2027-12-31")

    assert report["tax_collected"] == 0.0
    assert report["tax_paid"] == 0.0
    assert report["net_payable"] == 0.0
    assert report["accounts"] == []


def test_tax_summary_requires_both_dates(client):
    headers = login(client)
    assert client.get("/api/v1/reports/tax-summary", headers=headers).status_code == 400
    assert client.get("/api/v1/reports/tax-summary?from_date=2026-01-01", headers=headers).status_code == 400
    assert (
        client.get("/api/v1/reports/tax-summary?from_date=2026-01-01&to_date=nope", headers=headers).status_code == 400
    )
