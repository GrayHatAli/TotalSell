from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.customer import Customer
from app.models.inventory import InventoryLot
from app.models.product import Product
from app.models.purchase import PurchaseInvoice
from app.models.sale import SaleInvoice, SaleItem, SaleReturn, SaleReturnItem
from app.models.supplier import Supplier

_Q = Decimal("0.01")


def _d(v: Any) -> Decimal:
    return Decimal(str(v or 0))


def _rounded(v: Any) -> Decimal:
    """Round an SQL aggregate back to the stored 2dp scale.

    Postgres sums NUMERIC exactly but SQLite returns a float for SUM over
    NUMERIC, so rounding here makes both engines produce the same figure the
    per-row Python sum produced.
    """
    return _d(v).quantize(_Q, rounding=ROUND_HALF_UP)


def get_sales_report(db: Session, from_date: datetime, to_date: datetime) -> dict:
    """Aggregate in SQL: loading every invoice and item to sum them in Python
    does not survive a few hundred thousand rows."""
    window = (SaleInvoice.date >= from_date, SaleInvoice.date <= to_date)

    total_sales, invoice_count = (
        db.query(func.coalesce(func.sum(SaleInvoice.total), 0), func.count(SaleInvoice.id))
        .filter(*window)
        .one()
    )
    returns_total = _rounded(
        db.query(func.coalesce(func.sum(SaleReturn.total), 0))
        .filter(SaleReturn.date >= from_date, SaleReturn.date <= to_date)
        .scalar()
    )

    by_customer: dict[int, dict] = {}
    for cust_id, name, total, count in (
        db.query(
            SaleInvoice.customer_id,
            Customer.name,
            func.sum(SaleInvoice.total),
            func.count(SaleInvoice.id),
        )
        .outerjoin(Customer, Customer.id == SaleInvoice.customer_id)
        .filter(*window)
        .group_by(SaleInvoice.customer_id, Customer.name)
        .all()
    ):
        row = by_customer.setdefault(cust_id or 0, {"name": "Walk-in", "total": Decimal("0"), "count": 0})
        if name:
            row["name"] = name
        row["total"] += _rounded(total)
        row["count"] += count

    by_product: dict[int, dict] = {}
    for pid, name, total, qty in (
        db.query(
            SaleItem.product_id,
            Product.name,
            func.sum(SaleItem.line_total),
            func.sum(SaleItem.quantity),
        )
        .join(SaleInvoice, SaleInvoice.id == SaleItem.invoice_id)
        .outerjoin(Product, Product.id == SaleItem.product_id)
        .filter(*window)
        .group_by(SaleItem.product_id, Product.name)
        .all()
    ):
        row = by_product.setdefault(pid or 0, {"name": "Unknown", "total": Decimal("0"), "qty": Decimal("0")})
        if name:
            row["name"] = name
        row["total"] += _rounded(total)
        row["qty"] += _rounded(qty)

    # Returns reduce the same customer and product rows, so the parts add up to
    # total_revenue. A return can reference an invoice outside the window, so the
    # customer join must not filter the invoice by date.
    for cust_id, name, total in (
        db.query(SaleInvoice.customer_id, Customer.name, func.sum(SaleReturn.total))
        .join(SaleInvoice, SaleInvoice.id == SaleReturn.sale_invoice_id)
        .outerjoin(Customer, Customer.id == SaleInvoice.customer_id)
        .filter(SaleReturn.date >= from_date, SaleReturn.date <= to_date)
        .group_by(SaleInvoice.customer_id, Customer.name)
        .all()
    ):
        row = by_customer.setdefault(cust_id or 0, {"name": "Walk-in", "total": Decimal("0"), "count": 0})
        if name:
            row["name"] = name
        row["total"] -= _rounded(total)

    for pid, name, total, qty in (
        db.query(
            SaleReturnItem.product_id,
            Product.name,
            func.sum(SaleReturnItem.line_total),
            func.sum(SaleReturnItem.quantity),
        )
        .join(SaleReturn, SaleReturn.id == SaleReturnItem.return_id)
        .outerjoin(Product, Product.id == SaleReturnItem.product_id)
        .filter(SaleReturn.date >= from_date, SaleReturn.date <= to_date)
        .group_by(SaleReturnItem.product_id, Product.name)
        .all()
    ):
        row = by_product.setdefault(pid or 0, {"name": "Unknown", "total": Decimal("0"), "qty": Decimal("0")})
        if name:
            row["name"] = name
        row["total"] -= _rounded(total)
        row["qty"] -= _rounded(qty)

    total_revenue = _rounded(total_sales) - returns_total

    return {
        "total_revenue": float(total_revenue),
        "returns_total": float(returns_total),
        "invoice_count": invoice_count,
        "from_date": from_date.isoformat(),
        "to_date": to_date.isoformat(),
        "by_customer": [
            {"customer_id": k, "name": v["name"], "total": float(v["total"]), "count": v["count"]}
            for k, v in sorted(by_customer.items(), key=lambda x: x[1]["total"], reverse=True)
        ],
        "by_product": [
            {"product_id": k, "name": v["name"], "total": float(v["total"]), "quantity": float(v["qty"])}
            for k, v in sorted(by_product.items(), key=lambda x: x[1]["total"], reverse=True)
        ],
    }


def get_purchase_report(db: Session, from_date: datetime, to_date: datetime) -> dict:
    window = (PurchaseInvoice.date >= from_date, PurchaseInvoice.date <= to_date)

    total_purchases, invoice_count = (
        db.query(func.coalesce(func.sum(PurchaseInvoice.total), 0), func.count(PurchaseInvoice.id))
        .filter(*window)
        .one()
    )

    by_supplier: dict[int, dict] = {}
    for sid, name, total, count in (
        db.query(
            PurchaseInvoice.supplier_id,
            Supplier.name,
            func.sum(PurchaseInvoice.total),
            func.count(PurchaseInvoice.id),
        )
        .outerjoin(Supplier, Supplier.id == PurchaseInvoice.supplier_id)
        .filter(*window)
        .group_by(PurchaseInvoice.supplier_id, Supplier.name)
        .all()
    ):
        row = by_supplier.setdefault(sid or 0, {"name": "Unknown", "total": Decimal("0"), "count": 0})
        if name:
            row["name"] = name
        row["total"] += _rounded(total)
        row["count"] += count

    return {
        "total_purchases": float(_rounded(total_purchases)),
        "invoice_count": invoice_count,
        "from_date": from_date.isoformat(),
        "to_date": to_date.isoformat(),
        "by_supplier": [
            {"supplier_id": k, "name": v["name"], "total": float(v["total"]), "count": v["count"]}
            for k, v in sorted(by_supplier.items(), key=lambda x: x[1]["total"], reverse=True)
        ],
    }


def get_inventory_report(db: Session) -> dict:
    # Lots are the authoritative on-hand quantity: they include sale returns
    # and stock adjustments that a plain IN/OUT movement sum misses.
    stock_by_product = dict(
        db.query(InventoryLot.product_id, func.coalesce(func.sum(InventoryLot.remaining_quantity), 0))
        .group_by(InventoryLot.product_id)
        .all()
    )
    # One join for the category name; resolving it per row was an N+1 query.
    products = (
        db.query(Product)
        .options(joinedload(Product.category))
        .filter(Product.deleted_at.is_(None))
        .all()
    )
    items = []
    for p in products:
        category_name = p.category.name if p.category else None
        stock = float(_d(stock_by_product.get(p.id, 0)))
        items.append({
            "product_id": p.id,
            "name": p.name,
            "sku": p.sku,
            "category": category_name,
            "stock": stock,
            "min_stock": float(_d(p.min_stock)),
            "cost_price": float(_d(p.cost_price)),
            "sale_price": float(_d(p.sale_price)),
            "low_stock": p.min_stock is not None and stock < float(_d(p.min_stock)),
        })
    return {"items": items, "low_stock_count": sum(1 for i in items if i["low_stock"])}
