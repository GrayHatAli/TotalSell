import os


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _history(client, headers, customer_id: int, start: str, end: str) -> dict:
    resp = client.get(
        f"/api/v1/reports/customer-history?customer_id={customer_id}&from_date={start}&to_date={end}",
        headers=headers,
    )
    assert resp.status_code == 200
    return resp.json()["data"]


def _seed(client, headers) -> dict:
    """Two customers: one buys twice and returns part of the first invoice."""
    cat = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    prod = client.post(
        "/api/v1/products", json={"name": "P1", "category_id": cat, "sale_price": 100, "cost_price": 50}, headers=headers
    ).json()["meta"]["id"]
    sup = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    buyer = client.post("/api/v1/customers", json={"name": "Buyer"}, headers=headers).json()["meta"]["id"]
    other = client.post("/api/v1/customers", json={"name": "Other"}, headers=headers).json()["meta"]["id"]

    purchase = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": sup,
            "date": "2026-02-01T00:00:00",
            "items": [{"product_id": prod, "quantity": 10, "unit_cost": 50}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert purchase.status_code == 200

    def sell(customer_id: int, date: str, quantity: int) -> dict:
        resp = client.post(
            "/api/v1/sale-invoices",
            json={
                "customer_id": customer_id,
                "date": date,
                "items": [{"product_id": prod, "quantity": quantity, "unit_price": 100}],
                "payment_method": "cash",
                "payment_status": "paid",
            },
            headers=headers,
        )
        assert resp.status_code == 200
        return resp.json()

    first = sell(buyer, "2026-03-21T00:00:00", 2)  # 200
    second = sell(buyer, "2026-05-01T00:00:00", 1)  # 100
    sell(other, "2026-03-21T00:00:00", 1)

    returned = client.post(
        f"/api/v1/sale-invoices/{first['meta']['id']}/returns",
        json={"items": [{"product_id": prod, "quantity": 1}]},
        headers=headers,
    )
    assert returned.status_code == 200

    return {
        "buyer": buyer,
        "other": other,
        "first_total": first["data"]["total"],
        "second_total": second["data"]["total"],
        "return_total": returned.json()["data"]["total"],
    }


def test_customer_history_lists_only_that_customers_invoices(client):
    headers = login(client)
    seeded = _seed(client, headers)

    report = _history(client, headers, seeded["buyer"], "2026-01-01", "2026-12-31")

    assert report["customer"]["name"] == "Buyer"
    assert report["invoice_count"] == 2
    dates = [row["date"] for row in report["invoices"]]
    assert dates == sorted(dates, reverse=True)  # newest first
    assert report["total"] == seeded["first_total"] + seeded["second_total"]
    assert report["returned"] == seeded["return_total"]
    assert report["net"] == report["total"] - report["returned"]
    assert sum(row["net"] for row in report["invoices"]) == report["net"]

    only_first = next(row for row in report["invoices"] if row["returned"] > 0)
    assert only_first["net"] == only_first["total"] - only_first["returned"]


def test_customer_history_follows_the_window_and_the_jalali_boundary(client):
    headers = login(client)
    seeded = _seed(client, headers)

    # 2026-03-21 is 1 Farvardin 1405, the day the first invoice was posted.
    single_day = _history(client, headers, seeded["buyer"], "2026-03-21", "2026-03-21")
    assert single_day["invoice_count"] == 1
    assert single_day["invoices"][0]["date"].startswith("2026-03-21")

    before = _history(client, headers, seeded["buyer"], "2026-01-01", "2026-03-20")
    assert before["invoice_count"] == 0
    assert before["total"] == 0.0
    assert before["invoices"] == []


def test_customer_history_keeps_returns_of_older_invoices(client):
    headers = login(client)
    seeded = _seed(client, headers)
    first_invoice = next(
        row
        for row in _history(client, headers, seeded["buyer"], "2026-01-01", "2026-12-31")["invoices"]
        if row["date"].startswith("2026-03-21")
    )
    # _seed already returned one unit; add an April return against the March invoice.
    invoice = client.get(f"/api/v1/sale-invoices/{first_invoice['invoice_id']}", headers=headers).json()["data"]
    product_id = invoice["items"][0]["product_id"]
    assert client.post(
        f"/api/v1/sale-invoices/{first_invoice['invoice_id']}/returns",
        json={"date": "2026-04-10T00:00:00", "items": [{"product_id": product_id, "quantity": 1}]},
        headers=headers,
    ).status_code == 200

    april = _history(client, headers, seeded["buyer"], "2026-04-01", "2026-04-30")

    assert april["invoice_count"] == 0
    assert april["total"] == 0.0
    assert april["returned"] == 100.0
    assert april["net"] == -100.0
    assert april["out_of_range_returns"] == [
        {
            "invoice_id": first_invoice["invoice_id"],
            "number": first_invoice["number"],
            "date": first_invoice["date"],
            "returned": 100.0,
        }
    ]
    sales = client.get(
        "/api/v1/reports/sales?from_date=2026-04-01&to_date=2026-04-30", headers=headers
    ).json()["data"]
    assert sales["returns_total"] == april["returned"]


def test_customer_history_rejects_bad_requests(client):
    headers = login(client)
    seeded = _seed(client, headers)

    assert client.get("/api/v1/reports/customer-history?from_date=2026-01-01&to_date=2026-12-31", headers=headers).status_code == 400
    assert (
        client.get(
            f"/api/v1/reports/customer-history?customer_id={seeded['buyer']}&from_date=2026-01-01", headers=headers
        ).status_code
        == 400
    )
    assert (
        client.get(
            f"/api/v1/reports/customer-history?customer_id={seeded['buyer']}&from_date=2026-01-01&to_date=nope",
            headers=headers,
        ).status_code
        == 400
    )
    assert (
        client.get(
            "/api/v1/reports/customer-history?customer_id=999&from_date=2026-01-01&to_date=2026-12-31", headers=headers
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/reports/customer-history?customer_id={seeded['buyer']}&from_date=2026-01-01&to_date=2026-12-31"
        ).status_code
        == 401
    )
