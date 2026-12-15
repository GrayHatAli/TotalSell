import os
from decimal import Decimal

from app.database import SessionLocal
from app.models.purchase import PurchaseInvoice
from app.models.sale import SaleInvoice
from app.services.invoice_pdf import render_invoice_html
from app.services.payment import _settled_amount


def login(client) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _post(client, headers, path: str, payload: dict) -> dict:
    resp = client.post(f"/api/v1/{path}", json=payload, headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _seed(client, headers) -> dict[str, int]:
    cat = _post(client, headers, "categories", {"name": "Docs"})["meta"]["id"]
    a = _post(client, headers, "products", {"name": "Widget", "category_id": cat, "sale_price": 300, "cost_price": 100})["meta"]["id"]
    b = _post(client, headers, "products", {"name": "Gadget", "category_id": cat, "sale_price": 500, "cost_price": 200})["meta"]["id"]
    supplier = _post(client, headers, "suppliers", {"name": "Acme Supply", "phone": "+1 555 0100"})["meta"]["id"]
    customer = _post(client, headers, "customers", {"name": "Acme Customer"})["meta"]["id"]
    purchase = _post(client, headers, "purchase-invoices", {
        "supplier_id": supplier,
        "date": "2026-03-01T00:00:00",
        "items": [{"product_id": a, "quantity": 10, "unit_cost": 100}, {"product_id": b, "quantity": 5, "unit_cost": 200}],
        "shipping": 25,
        "payment_method": "credit",
        "payment_status": "unpaid",
    })["meta"]["id"]
    return {"a": a, "b": b, "supplier": supplier, "customer": customer, "purchase": purchase}


def _sale(client, headers, seed, *, status="unpaid") -> int:
    return _post(client, headers, "sale-invoices", {
        "customer_id": seed["customer"],
        "date": "2026-04-01T00:00:00",
        "items": [
            {"product_id": seed["a"], "quantity": 2, "unit_price": 300, "tax_pct": 9},
            {"product_id": seed["b"], "quantity": 1, "unit_price": 500, "discount_pct": 10},
        ],
        "discount_pct": 5,
        "notes": "Deliver to the back gate",
        "payment_method": "credit" if status != "paid" else "cash",
        "payment_status": status,
    })["meta"]["id"]


def _html(invoice_id: int, doc_type: str = "sale", locale: str = "en") -> tuple[str, Decimal]:
    db = SessionLocal()
    try:
        if doc_type == "sale":
            invoice = db.get(SaleInvoice, invoice_id)
            paid = _settled_amount(db, "SALE", invoice_id)
            party = invoice.customer
        else:
            invoice = db.get(PurchaseInvoice, invoice_id)
            paid = _settled_amount(db, "PURCHASE", invoice_id)
            party = invoice.supplier
        html = render_invoice_html(invoice, party, doc_type=doc_type, paid=paid, locale=locale)
        return html, Decimal(str(invoice.total))
    finally:
        db.close()


def test_sale_pdf_shows_line_items_and_stored_totals(client):
    headers = login(client)
    seed = _seed(client, headers)
    sale_id = _sale(client, headers, seed)

    invoice = client.get(f"/api/v1/sale-invoices/{sale_id}", headers=headers).json()["data"]
    html, _ = _html(sale_id)

    # Every line item, with its own figures.
    for name in ("Widget", "Gadget"):
        assert name in html
    assert '<td class="num">654.00</td>' in html  # 2 x 300 plus 9% line tax
    assert "10.00" in html  # the 10% line discount
    # Header block.
    assert invoice["number"] in html
    assert "Acme Customer" in html
    assert "2026-04-01" in html
    # Totals are the stored ones, not recomputed.
    for key in ("subtotal", "discount_amount", "tax_amount", "total"):
        assert f"{Decimal(str(invoice[key])):,.2f}" in html, key
    assert "Deliver to the back gate" in html


def test_unpaid_invoice_owes_the_whole_total(client):
    headers = login(client)
    seed = _seed(client, headers)
    sale_id = _sale(client, headers, seed)

    html, total = _html(sale_id)

    assert "Balance due" in html
    assert f"{total:,.2f}" in html
    # Paid is zero and the balance repeats the total.
    assert '<td class="amount">0.00</td>' in html


def test_partial_payment_reduces_the_balance(client):
    headers = login(client)
    seed = _seed(client, headers)
    sale_id = _sale(client, headers, seed)
    total = Decimal(client.get(f"/api/v1/sale-invoices/{sale_id}", headers=headers).json()["data"]["total"])

    _post(client, headers, "payments", {
        "reference_type": "SALE",
        "reference_id": sale_id,
        "amount": 100,
        "method": "cash",
        "date": "2026-04-02T00:00:00",
    })

    html, _ = _html(sale_id)
    assert "100.00" in html
    assert f"{total - Decimal('100'):,.2f}" in html


def test_invoice_marked_paid_at_posting_has_no_balance(client):
    headers = login(client)
    seed = _seed(client, headers)
    sale_id = _sale(client, headers, seed, status="paid")

    html, total = _html(sale_id)

    # No Payment row exists for a cash sale; the status is what marks it settled.
    assert f"{total:,.2f}" in html
    assert '<tr class="grand"><td>Balance due</td><td class="amount">0.00</td></tr>' in html


def test_purchase_pdf_has_shipping_and_supplier(client):
    headers = login(client)
    seed = _seed(client, headers)

    invoice = client.get(f"/api/v1/purchase-invoices/{seed['purchase']}", headers=headers).json()["data"]
    html, _ = _html(seed["purchase"], doc_type="purchase")

    assert "Purchase invoice" in html
    assert "Acme Supply" in html
    assert "+1 555 0100" in html
    assert "Shipping" in html
    assert "25.00" in html
    assert f"{Decimal(str(invoice['subtotal'])):,.2f}" in html
    assert f"{Decimal(str(invoice['total'])):,.2f}" in html


def test_zero_discount_and_tax_rows_are_omitted(client):
    headers = login(client)
    seed = _seed(client, headers)
    sale_id = _post(client, headers, "sale-invoices", {
        "customer_id": seed["customer"],
        "date": "2026-04-03T00:00:00",
        "items": [{"product_id": seed["a"], "quantity": 1, "unit_price": 300, "tax_pct": 0}],
        "payment_method": "credit",
        "payment_status": "unpaid",
    })["meta"]["id"]

    html, _ = _html(sale_id)

    assert "Subtotal" in html
    assert "Discount</td>" not in html
    assert "Tax</td>" not in html
    assert "300.00" in html


def test_names_are_html_escaped(client):
    headers = login(client)
    seed = _seed(client, headers)
    customer = _post(client, headers, "customers", {"name": "<script>alert(1)</script> & Co"})["meta"]["id"]
    sale_id = _post(client, headers, "sale-invoices", {
        "customer_id": customer,
        "date": "2026-04-04T00:00:00",
        "items": [{"product_id": seed["a"], "quantity": 1, "unit_price": 300}],
        "notes": "<b>bold</b>",
        "payment_method": "credit",
        "payment_status": "unpaid",
    })["meta"]["id"]

    html, _ = _html(sale_id)

    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "&amp; Co" in html
    assert "<b>bold</b>" not in html


def test_persian_locale_renders_rtl(client):
    headers = login(client)
    seed = _seed(client, headers)
    sale_id = _sale(client, headers, seed)

    html, _ = _html(sale_id, locale="fa")

    assert 'dir="rtl"' in html
    assert "فاکتور فروش" in html
    assert "جمع کل" in html
    # The Persian document shows the Solar Hijri date, not the Gregorian one.
    assert "۱۴۰۵/۰۱/۱۲" in html
    assert "2026-04-01" not in html


def test_pdf_endpoint_requires_auth_and_returns_a_pdf(client):
    headers = login(client)
    seed = _seed(client, headers)
    sale_id = _sale(client, headers, seed)

    assert client.get(f"/api/v1/reports/invoices/{sale_id}/pdf").status_code == 401
    assert client.get("/api/v1/reports/invoices/9999/pdf", headers=headers).status_code == 404

    resp = client.get(f"/api/v1/reports/invoices/{sale_id}/pdf?type=sale&locale=fa", headers=headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF-")
    assert len(resp.content) > 1000
