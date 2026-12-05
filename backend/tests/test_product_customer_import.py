import io
import os

from openpyxl import Workbook, load_workbook

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def login(client) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def make_xlsx(rows) -> io.BytesIO:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def upload(client, headers, path: str, buf: io.BytesIO, query: str = ""):
    return client.post(
        f"/api/v1/{path}{query}",
        files={"file": ("import.xlsx", buf, XLSX)},
        headers=headers,
    )


def _names(client, headers, path: str) -> dict[str, dict]:
    items = client.get(f"/api/v1/{path}?page_size=100", headers=headers).json()["data"]
    return {item["name"]: item for item in items}


def test_product_import_creates_rows_skips_existing_sku_and_reports(client):
    headers = login(client)
    client.post("/api/v1/categories", json={"name": "Beverages"}, headers=headers)
    client.post("/api/v1/products", json={"name": "Existing", "sku": "SKU-OLD"}, headers=headers)

    resp = upload(client, headers, "products/import", make_xlsx([
        ["name", "sku", "barcode", "brand", "category", "product_type", "unit", "cost_price", "sale_price", "min_stock", "active"],
        ["Cola", "SKU-COLA", "111", "Acme", "Beverages", "physical", "pcs", 1.5, 2.5, 3, "yes"],
        ["Water", "", "", "", "Beverages", "", "", "", 1, "", ""],
        ["Duplicate", "SKU-OLD", "", "", "", "", "", "", "", "", ""],
    ]))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["data"] == {"created": 2, "skipped": 1, "failed": 0}
    assert body["meta"] == {"total_rows": 3, "dry_run": False}

    products = _names(client, headers, "products")
    assert products["Cola"]["sku"] == "SKU-COLA"
    assert products["Cola"]["barcode"] == "111"
    assert products["Cola"]["brand"] == "Acme"
    assert products["Cola"]["unit"] == "pcs"
    assert products["Cola"]["sale_price"] == 2.5
    assert products["Cola"]["min_stock"] == 3
    assert products["Cola"]["category_name"] == "Beverages"
    # A blank SKU is allocated from the category code, like the create endpoint.
    assert products["Water"]["sku"] == "1000-0001"
    assert products["Water"]["active"] is True


def test_product_import_rejects_the_whole_file_on_bad_rows(client):
    headers = login(client)
    client.post("/api/v1/categories", json={"name": "Beverages"}, headers=headers)

    resp = upload(client, headers, "products/import", make_xlsx([
        ["name", "sku", "category", "cost_price"],
        ["Good", "SKU-GOOD", "Beverages", 1],
        ["", "SKU-NO-NAME", "", ""],
        ["Bad Price", "SKU-BAD-PRICE", "", "abc"],
        ["No Category", "SKU-NO-CAT", "Missing", ""],
    ]))
    assert resp.status_code == 400, resp.text
    error = resp.json()["error"]
    assert error["code"] == "import_rejected"
    assert error["details"]["errors"] == [
        {"row": 3, "reason": "name is required"},
        {"row": 4, "reason": "cost_price must be a number"},
        {"row": 5, "reason": 'category "Missing" not found'},
    ]
    assert _names(client, headers, "products") == {}


def test_product_import_dry_run_counts_without_writing(client):
    headers = login(client)

    resp = upload(client, headers, "products/import?dry_run=true", make_xlsx([
        ["name", "sku"],
        ["Dry Run Product", "SKU-DRY"],
    ]))
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["created"] == 1
    assert resp.json()["meta"]["dry_run"] is True

    assert _names(client, headers, "products") == {}


def test_product_template_downloads_and_imports(client):
    headers = login(client)
    resp = client.get("/api/v1/products/import-template", headers=headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == XLSX
    wb = load_workbook(io.BytesIO(resp.content))
    ws = wb.active
    assert ws is not None
    assert [c.value for c in ws[1]][:4] == ["name", "sku", "barcode", "brand"]
    wb.close()

    # The template's own example row must be importable once its category exists.
    client.post("/api/v1/categories", json={"name": "Beverages"}, headers=headers)
    upload_resp = upload(client, headers, "products/import", io.BytesIO(resp.content))
    assert upload_resp.status_code == 200, upload_resp.text
    assert upload_resp.json()["data"]["created"] == 1
    assert "Example product" in _names(client, headers, "products")


def test_customer_import_creates_rows_and_skips_existing_phone(client):
    headers = login(client)
    client.post("/api/v1/customers", json={"name": "Existing", "phone": "+1 555 9999"}, headers=headers)

    resp = upload(client, headers, "customers/import", make_xlsx([
        ["name", "phone", "email", "customer_group", "credit_limit", "active"],
        ["Acme Customer", "+1 555 0100", "acme@example.com", "retail", 1000, "yes"],
        ["Second Customer", "+1 555 0200", "", "", 0, "no"],
        ["Duplicate Customer", "+1 555 9999", "", "", "", ""],
    ]))
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"] == {"created": 2, "skipped": 1, "failed": 0}

    customers = _names(client, headers, "customers")
    assert customers["Acme Customer"]["email"] == "acme@example.com"
    assert customers["Acme Customer"]["customer_group"] == "retail"
    assert customers["Acme Customer"]["credit_limit"] == 1000
    assert customers["Second Customer"]["active"] is False


def test_customer_import_rejects_the_whole_file_on_bad_rows(client):
    headers = login(client)

    resp = upload(client, headers, "customers/import", make_xlsx([
        ["name", "phone", "credit_limit"],
        ["Good", "+1 555 0100", 10],
        ["", "+1 555 0200", ""],
        ["Bad Limit", "+1 555 0300", -5],
    ]))
    assert resp.status_code == 400, resp.text
    error = resp.json()["error"]
    assert error["code"] == "import_rejected"
    assert error["details"]["errors"] == [
        {"row": 3, "reason": "name is required"},
        {"row": 4, "reason": "credit_limit must be zero or greater"},
    ]
    assert _names(client, headers, "customers") == {}


def test_customer_template_downloads_with_headers(client):
    headers = login(client)
    resp = client.get("/api/v1/customers/import-template", headers=headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == XLSX
    wb = load_workbook(io.BytesIO(resp.content))
    ws = wb.active
    assert ws is not None
    assert [c.value for c in ws[1]] == [
        "name", "phone", "email", "national_id", "customer_group",
        "credit_limit", "address", "notes", "active",
    ]
    wb.close()
