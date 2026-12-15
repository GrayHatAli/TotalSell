import os
from datetime import date


def _login(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _seed(client, headers):
    cat = client.post("/api/v1/categories", json={"name": "Pag"}, headers=headers).json()["meta"]["id"]
    products = [
        client.post(
            "/api/v1/products",
            json={"name": f"Prod {i}", "category_id": cat, "sale_price": 100, "cost_price": 50},
            headers=headers,
        ).json()["meta"]["id"]
        for i in range(2)
    ]
    supplier = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    customers = [
        client.post("/api/v1/customers", json={"name": f"Cust {i}"}, headers=headers).json()["meta"]["id"]
        for i in range(2)
    ]
    purchase = client.post(
        "/api/v1/purchase-invoices",
        json={
            "supplier_id": supplier,
            "date": "2026-06-01T00:00:00",
            "items": [
                {"product_id": products[0], "quantity": 5, "unit_cost": 50},
                {"product_id": products[1], "quantity": 4, "unit_cost": 60},
            ],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert purchase.status_code == 200, purchase.text
    sales = []
    for i, customer in enumerate(customers):
        resp = client.post(
            "/api/v1/sale-invoices",
            json={
                "customer_id": customer,
                "date": f"2026-06-0{i + 2}T00:00:00",
                "items": [{"product_id": products[i], "quantity": 1, "unit_price": 100}],
                "payment_method": "credit",
                "payment_status": "unpaid",
            },
            headers=headers,
        )
        assert resp.status_code == 200, resp.text
        sales.append(resp.json()["meta"]["id"])
    return {"products": products, "customers": customers, "supplier": supplier, "sales": sales}


def test_stock_movements_paginate_while_totals_cover_the_window(client):
    headers = _login(client)
    _seed(client, headers)
    qs = "from_date=2026-01-01&to_date=2026-12-31"

    full = client.get(f"/api/v1/reports/stock-movements?{qs}", headers=headers).json()
    assert full["meta"]["page"] == 1
    assert full["meta"]["page_size"] == 200
    assert full["meta"]["collections"]["movements"] == len(full["data"]["movements"]) >= 3

    first = client.get(f"/api/v1/reports/stock-movements?{qs}&page=1&page_size=2", headers=headers).json()
    second = client.get(f"/api/v1/reports/stock-movements?{qs}&page=2&page_size=2", headers=headers).json()

    assert first["meta"] == {
        "page": 1,
        "page_size": 2,
        "total": full["meta"]["collections"]["movements"],
        "collections": {"movements": full["meta"]["collections"]["movements"]},
    }
    assert len(first["data"]["movements"]) == 2
    assert len(second["data"]["movements"]) >= 1
    assert {m["id"] for m in first["data"]["movements"]}.isdisjoint({m["id"] for m in second["data"]["movements"]})
    # Window totals do not shrink to the page.
    for key in ("movement_count", "in_quantity", "out_quantity", "net_quantity"):
        assert first["data"][key] == full["data"][key]


def test_sales_and_inventory_reports_paginate_collections(client):
    headers = _login(client)
    seed = _seed(client, headers)
    qs = "from_date=2026-01-01&to_date=2026-12-31"

    full_sales = client.get(f"/api/v1/reports/sales?{qs}", headers=headers).json()
    page_one = client.get(f"/api/v1/reports/sales?{qs}&page=1&page_size=1", headers=headers).json()
    page_two = client.get(f"/api/v1/reports/sales?{qs}&page=2&page_size=1", headers=headers).json()

    assert full_sales["meta"]["collections"]["by_product"] == 2
    assert full_sales["meta"]["collections"]["by_customer"] == 2
    assert page_one["meta"]["collections"] == {"by_customer": 2, "by_product": 2}
    assert len(page_one["data"]["by_product"]) == 1
    assert len(page_two["data"]["by_product"]) == 1
    assert page_one["data"]["by_product"][0]["product_id"] != page_two["data"]["by_product"][0]["product_id"]
    assert page_one["data"]["total_revenue"] == full_sales["data"]["total_revenue"]

    full_inventory = client.get("/api/v1/reports/inventory", headers=headers).json()
    inventory_page = client.get("/api/v1/reports/inventory?page=1&page_size=1", headers=headers).json()
    assert len(inventory_page["data"]["items"]) == 1
    assert inventory_page["meta"]["collections"]["items"] == 2
    assert inventory_page["data"]["total_stock_value"] == full_inventory["data"]["total_stock_value"]
    assert inventory_page["data"]["items"][0]["product_id"] in seed["products"]


def test_customer_history_and_aging_paginate_parties(client):
    headers = _login(client)
    seed = _seed(client, headers)
    qs = "from_date=2026-01-01&to_date=2026-12-31"

    history = client.get(
        f"/api/v1/reports/customer-history?customer_id={seed['customers'][0]}&{qs}",
        headers=headers,
    ).json()
    assert history["meta"]["collections"]["invoices"] == 1

    # A second invoice for the same customer makes the collection long enough to page.
    second_sale = client.post(
        "/api/v1/sale-invoices",
        json={
            "customer_id": seed["customers"][0],
            "date": "2026-06-05T00:00:00",
            "items": [{"product_id": seed["products"][0], "quantity": 1, "unit_price": 100}],
            "payment_method": "credit",
            "payment_status": "unpaid",
        },
        headers=headers,
    )
    assert second_sale.status_code == 200, second_sale.text
    full_history = client.get(
        f"/api/v1/reports/customer-history?customer_id={seed['customers'][0]}&{qs}",
        headers=headers,
    ).json()
    paged = client.get(
        f"/api/v1/reports/customer-history?customer_id={seed['customers'][0]}&{qs}&page=1&page_size=1",
        headers=headers,
    ).json()
    assert paged["meta"]["collections"]["invoices"] == 2
    assert len(paged["data"]["invoices"]) == 1
    assert paged["data"]["invoice_count"] == 2
    assert paged["data"]["total"] == full_history["data"]["total"]

    as_of = date(2026, 12, 31).isoformat()
    full_aging = client.get(f"/api/v1/reports/aging?as_of={as_of}", headers=headers).json()
    aging = client.get(f"/api/v1/reports/aging?as_of={as_of}&page=1&page_size=1", headers=headers).json()
    assert aging["meta"]["collections"]["receivable.parties"] == 2
    assert len(aging["data"]["receivable"]["parties"]) == 1
    assert aging["data"]["receivable"]["total"] == full_aging["data"]["receivable"]["total"] == 300.0


def test_report_pagination_rejects_invalid_pages(client):
    headers = _login(client)
    assert client.get("/api/v1/reports/inventory?page=0", headers=headers).status_code == 422
    assert client.get("/api/v1/reports/inventory?page_size=201", headers=headers).status_code == 422
