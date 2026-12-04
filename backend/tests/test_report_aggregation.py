"""The report rewrite must return exactly what the per-row Python sum returned.

The reference functions below are the previous implementation's approach: load
the invoices and items and add them up in Python. Keeping them here is the point
of the test — they are the oracle for the grouped SQL path.
"""

import os
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import joinedload

from app.database import SessionLocal
from app.models.customer import Customer
from app.models.product import Product
from app.models.purchase import PurchaseInvoice
from app.models.sale import SaleInvoice, SaleReturn
from app.models.supplier import Supplier
from app.services.reports import get_purchase_report, get_sales_report

START = datetime(2026, 1, 1, tzinfo=UTC)
END = datetime(2026, 12, 31, tzinfo=UTC)


def _d(v) -> Decimal:
    return Decimal(str(v or 0))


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


def _seed(client, headers) -> None:
    def create(path: str, payload: dict) -> int:
        return _post(client, headers, path, payload)["meta"]["id"]

    cat = create("categories", {"name": "Aggregate"})
    a = create("products", {"name": "Prod A", "category_id": cat, "sale_price": 300, "cost_price": 100})
    b = create("products", {"name": "Prod B", "category_id": cat, "sale_price": 500, "cost_price": 200})
    c = create("products", {"name": "Prod C", "category_id": cat, "sale_price": 120.75, "cost_price": 50.25})
    sup1 = create("suppliers", {"name": "Sup One"})
    sup2 = create("suppliers", {"name": "Sup Two"})
    cust1 = create("customers", {"name": "Cust One"})
    cust2 = create("customers", {"name": "Cust Two"})

    # Two suppliers, mixed line tax, a header discount and shipping.
    _post(client, headers, "purchase-invoices", {
        "supplier_id": sup1,
        "date": "2026-03-01T00:00:00",
        "items": [
            {"product_id": a, "quantity": 10, "unit_cost": 100, "tax_pct": 9},
            {"product_id": b, "quantity": 5, "unit_cost": 200},
        ],
        "payment_method": "credit",
        "payment_status": "unpaid",
    })
    _post(client, headers, "purchase-invoices", {
        "supplier_id": sup2,
        "date": "2026-03-05T00:00:00",
        "items": [{"product_id": c, "quantity": 4, "unit_cost": 50.25}],
        "discount_pct": 10,
        "shipping": 7,
        "payment_method": "credit",
        "payment_status": "unpaid",
    })
    # Outside the window: must not affect either report.
    _post(client, headers, "purchase-invoices", {
        "supplier_id": sup1,
        "date": "2025-06-01T00:00:00",
        "items": [{"product_id": a, "quantity": 1, "unit_cost": 100}],
        "payment_method": "credit",
        "payment_status": "unpaid",
    })

    # Mixed tax rates, line discount, header discount.
    first = _post(client, headers, "sale-invoices", {
        "customer_id": cust1,
        "date": "2026-04-01T00:00:00",
        "items": [
            {"product_id": a, "quantity": 2, "unit_price": 300, "tax_pct": 9},
            {"product_id": b, "quantity": 1, "unit_price": 500, "discount_pct": 10},
        ],
        "discount_pct": 5,
        "payment_method": "cash",
        "payment_status": "paid",
    })
    sale_id_a = first["meta"]["id"]
    _post(client, headers, "sale-invoices", {
        "date": "2026-04-02T00:00:00",
        "items": [
            {"product_id": c, "quantity": 1, "unit_price": 120.75, "tax_pct": 9},
            {"product_id": a, "quantity": 1, "unit_price": 300},
        ],
        "payment_method": "cash",
        "payment_status": "paid",
    })
    # Header tax as the fallback, since no line carries tax.
    _post(client, headers, "sale-invoices", {
        "customer_id": cust2,
        "date": "2026-04-03T00:00:00",
        "items": [{"product_id": a, "quantity": 1, "unit_price": 300, "tax_pct": 0}],
        "tax_pct": 9,
        "payment_method": "credit",
        "payment_status": "unpaid",
    })
    # A partial return nets the customer and product rows.
    ret = _post(client, headers, f"sale-invoices/{sale_id_a}/returns", {
        "items": [{"product_id": a, "quantity": 1}],
    })
    assert ret["success"] is True


def _per_row_sales_report(db, start: datetime, end: datetime) -> dict:
    invoices = (
        db.query(SaleInvoice)
        .options(joinedload(SaleInvoice.items))
        .filter(SaleInvoice.date >= start, SaleInvoice.date <= end)
        .all()
    )
    returns = (
        db.query(SaleReturn)
        .options(joinedload(SaleReturn.items))
        .filter(SaleReturn.date >= start, SaleReturn.date <= end)
        .all()
    )
    customer_names = dict(db.query(Customer.id, Customer.name).all())
    product_names = dict(db.query(Product.id, Product.name).all())

    returns_total = sum((_d(r.total) for r in returns), Decimal("0"))
    total_revenue = sum((_d(i.total) for i in invoices), Decimal("0")) - returns_total
    by_customer: dict[int, dict] = {}
    by_product: dict[int, dict] = {}

    for inv in invoices:
        cid = inv.customer_id or 0
        row = by_customer.setdefault(cid, {"name": "Walk-in", "total": Decimal("0"), "count": 0})
        if cid and cid in customer_names:
            row["name"] = customer_names[cid]
        row["total"] += _d(inv.total)
        row["count"] += 1
        for item in inv.items:
            pid = item.product_id or 0
            prow = by_product.setdefault(pid, {"name": "Unknown", "total": Decimal("0"), "qty": Decimal("0")})
            if pid in product_names:
                prow["name"] = product_names[pid]
            prow["total"] += _d(item.line_total)
            prow["qty"] += _d(item.quantity)

    for ret in returns:
        inv = db.get(SaleInvoice, ret.sale_invoice_id)
        cid = (inv.customer_id if inv else None) or 0
        row = by_customer.setdefault(cid, {"name": "Walk-in", "total": Decimal("0"), "count": 0})
        if cid and cid in customer_names:
            row["name"] = customer_names[cid]
        row["total"] -= _d(ret.total)
        for item in ret.items:
            pid = item.product_id or 0
            prow = by_product.setdefault(pid, {"name": "Unknown", "total": Decimal("0"), "qty": Decimal("0")})
            if pid in product_names:
                prow["name"] = product_names[pid]
            prow["total"] -= _d(item.line_total)
            prow["qty"] -= _d(item.quantity)

    return {
        "total_revenue": float(total_revenue),
        "returns_total": float(returns_total),
        "invoice_count": len(invoices),
        "from_date": start.isoformat(),
        "to_date": end.isoformat(),
        "by_customer": [
            {"customer_id": k, "name": v["name"], "total": float(v["total"]), "count": v["count"]}
            for k, v in sorted(by_customer.items(), key=lambda x: x[1]["total"], reverse=True)
        ],
        "by_product": [
            {"product_id": k, "name": v["name"], "total": float(v["total"]), "quantity": float(v["qty"])}
            for k, v in sorted(by_product.items(), key=lambda x: x[1]["total"], reverse=True)
        ],
    }


def _per_row_purchase_report(db, start: datetime, end: datetime) -> dict:
    invoices = (
        db.query(PurchaseInvoice)
        .filter(PurchaseInvoice.date >= start, PurchaseInvoice.date <= end)
        .all()
    )
    supplier_names = dict(db.query(Supplier.id, Supplier.name).all())

    by_supplier: dict[int, dict] = {}
    for inv in invoices:
        sid = inv.supplier_id or 0
        row = by_supplier.setdefault(sid, {"name": "Unknown", "total": Decimal("0"), "count": 0})
        if sid in supplier_names:
            row["name"] = supplier_names[sid]
        row["total"] += _d(inv.total)
        row["count"] += 1

    return {
        "total_purchases": float(sum((_d(i.total) for i in invoices), Decimal("0"))),
        "invoice_count": len(invoices),
        "from_date": start.isoformat(),
        "to_date": end.isoformat(),
        "by_supplier": [
            {"supplier_id": k, "name": v["name"], "total": float(v["total"]), "count": v["count"]}
            for k, v in sorted(by_supplier.items(), key=lambda x: x[1]["total"], reverse=True)
        ],
    }


def _sales_shape(report: dict) -> dict:
    return {
        "total_revenue": report["total_revenue"],
        "returns_total": report["returns_total"],
        "invoice_count": report["invoice_count"],
        "by_customer": [
            (r["customer_id"], r["name"], r["total"], r["count"]) for r in report["by_customer"]
        ],
        "by_product": [
            (r["product_id"], r["name"], r["total"], r["quantity"]) for r in report["by_product"]
        ],
    }


def _purchase_shape(report: dict) -> dict:
    return {
        "total_purchases": report["total_purchases"],
        "invoice_count": report["invoice_count"],
        "by_supplier": [
            (r["supplier_id"], r["name"], r["total"], r["count"]) for r in report["by_supplier"]
        ],
    }


def test_sales_aggregation_matches_per_row_computation(client):
    headers = login(client)
    _seed(client, headers)

    db = SessionLocal()
    try:
        expected = _per_row_sales_report(db, START, END)
        actual = get_sales_report(db, START, END)
    finally:
        db.close()

    assert _sales_shape(actual) == _sales_shape(expected)
    # The fixture must actually exercise the interesting paths, not zeros.
    assert actual["invoice_count"] == 3
    assert actual["returns_total"] > 0
    assert len(actual["by_customer"]) == 3  # two customers plus walk-in
    assert len(actual["by_product"]) == 3
    assert len({row["quantity"] for row in actual["by_product"]}) > 1


def test_purchase_aggregation_matches_per_row_computation(client):
    headers = login(client)
    _seed(client, headers)

    db = SessionLocal()
    try:
        expected = _per_row_purchase_report(db, START, END)
        actual = get_purchase_report(db, START, END)
    finally:
        db.close()

    assert _purchase_shape(actual) == _purchase_shape(expected)
    assert actual["invoice_count"] == 2  # the 2025 invoice is outside the window
    assert len(actual["by_supplier"]) == 2


def test_reports_on_empty_database_are_zero(client):
    db = SessionLocal()
    try:
        sales = get_sales_report(db, START, END)
        purchases = get_purchase_report(db, START, END)
        expected_sales = _per_row_sales_report(db, START, END)
        expected_purchases = _per_row_purchase_report(db, START, END)
    finally:
        db.close()

    assert _sales_shape(sales) == _sales_shape(expected_sales)
    assert _purchase_shape(purchases) == _purchase_shape(expected_purchases)
    assert sales["total_revenue"] == 0
    assert sales["returns_total"] == 0
    assert sales["invoice_count"] == 0
    assert sales["by_customer"] == []
    assert sales["by_product"] == []
    assert purchases["total_purchases"] == 0
    assert purchases["invoice_count"] == 0
    assert purchases["by_supplier"] == []
