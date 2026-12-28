import os


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def test_product_crud(client):
    headers = login(client)
    cat_resp = client.post("/api/v1/categories", json={"name": "Electronics"}, headers=headers)
    category_id = cat_resp.json()["meta"]["id"]

    tag_resp = client.post("/api/v1/tags", json={"name": "new"}, headers=headers)
    tag_id = tag_resp.json()["meta"]["id"]

    payload = {
        "name": "Test Product",
        "sku": "TP-001",
        "barcode": "123456789",
        "category_id": category_id,
        "sale_price": 100000,
        "cost_price": 60000,
        "product_type": "physical",
        "tag_ids": [tag_id],
        "custom_attributes": {"material": "plastic", "warranty_months": 12},
    }

    create_resp = client.post("/api/v1/products", json=payload, headers=headers)
    assert create_resp.status_code == 200
    body = create_resp.json()
    assert body["success"] is True
    assert body["data"]["name"] == "Test Product"
    product_id = body["meta"]["id"]

    get_resp = client.get(f"/api/v1/products/{product_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["custom_attributes"]["warranty_months"] == 12

    update_resp = client.patch(f"/api/v1/products/{product_id}", json={"sale_price": 120000}, headers=headers)
    assert update_resp.status_code == 200
    assert update_resp.json()["data"]["sale_price"] == 120000

    delete_resp = client.delete(f"/api/v1/products/{product_id}", headers=headers)
    assert delete_resp.status_code == 200

    get_after = client.get(f"/api/v1/products/{product_id}", headers=headers)
    assert get_after.status_code == 404


def test_product_list_filtering(client):
    headers = login(client)
    cat_resp = client.post("/api/v1/categories", json={"name": "Cat1"}, headers=headers)
    cat_id = cat_resp.json()["meta"]["id"]

    client.post("/api/v1/products", json={"name": "Prod A", "category_id": cat_id, "product_type": "physical"}, headers=headers)
    client.post("/api/v1/products", json={"name": "Prod B", "category_id": cat_id, "product_type": "service"}, headers=headers)

    resp = client.get(f"/api/v1/products?category_id={cat_id}&product_type=service", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["meta"]["total"] == 1


def test_product_search_all_columns(client):
    headers = login(client)
    cat_id = client.post("/api/v1/categories", json={"name": "Electronics"}, headers=headers).json()["meta"]["id"]
    tag_id = client.post("/api/v1/tags", json={"name": "fragile"}, headers=headers).json()["meta"]["id"]

    client.post(
        "/api/v1/products",
        json={
            "name": "Test Product",
            "brand": "Samsung",
            "sku": "TP-001",
            "category_id": cat_id,
            "sale_price": 250000,
            "cost_price": 180000,
            "product_type": "physical",
            "tag_ids": [tag_id],
        },
        headers=headers,
    )
    client.post("/api/v1/products", json={"name": "Other Item", "product_type": "physical"}, headers=headers)

    for term in ("Samsung", "sams", "TP-001", "fragile", "Electronics", "250000", "250,000", "180,000", "Test Product"):
        resp = client.get("/api/v1/products", params={"search": term}, headers=headers)
        assert resp.status_code == 200, term
        data = resp.json()["data"]
        assert [p["name"] for p in data] == ["Test Product"], term

    resp = client.get("/api/v1/products", params={"search": "does-not-exist"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["meta"]["total"] == 0


def test_opening_batch_generates_number_and_ignores_absent_expiry(client):
    headers = login(client)
    resp = client.post(
        "/api/v1/products",
        json={
            "name": "Batch Product",
            "product_type": "physical",
            "batches": [{"quantity": 5, "unit_cost": 1000, "purchase_date": "2026-06-15"}],
        },
        headers=headers,
    )
    assert resp.status_code == 200
    product_id = resp.json()["meta"]["id"]

    lots = client.get(f"/api/v1/products/{product_id}/inventory", headers=headers).json()["data"]["lots"]
    assert len(lots) == 1
    assert lots[0]["batch_number"].startswith("AUTO-")
    assert lots[0]["expiry_date"] is None
    assert lots[0]["remaining_quantity"] == 5
    # Batch cost fills the product purchase cost when it was left empty.
    assert resp.json()["data"]["cost_price"] == 1000
    stored = client.get(f"/api/v1/products/{product_id}", headers=headers).json()["data"]
    assert stored["cost_price"] == 1000
    # The batch is recorded as a purchase invoice dated at the batch purchase date.
    purchases = client.get("/api/v1/purchase-invoices", headers=headers).json()["data"]
    batch_purchase = [p for p in purchases if p["date"].startswith("2026-06-15")]
    assert len(batch_purchase) == 1
    assert batch_purchase[0]["number"].startswith("INV-P-")
    assert batch_purchase[0]["total"] == 5000.0
    assert batch_purchase[0]["payment_status"] == "unpaid"


def test_list_sort_ignores_non_column_names(client):
    headers = login(client)
    for path in ("products", "customers", "suppliers", "categories"):
        # "metadata" is a real class attribute but not a column; it used to 500.
        assert client.get(f"/api/v1/{path}?sort_by=metadata", headers=headers).status_code == 200, path
        assert client.get(f"/api/v1/{path}?sort_by=created_at&sort_dir=desc", headers=headers).status_code == 200, path
