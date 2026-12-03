from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.category import Category
from app.models.inventory import InventoryLot
from app.models.product import Product
from app.models.purchase import PurchaseInvoice
from app.models.sale import SaleInvoice, SaleItem, SaleReturn
from app.models.supplier import Supplier


def _d(v: Any) -> Decimal:
    return Decimal(str(v or 0))


def get_sales_report(db: Session, from_date: datetime, to_date: datetime) -> dict:
    query = (db.query(SaleInvoice)
             .options(
                joinedload(SaleInvoice.customer),
                joinedload(SaleInvoice.items).joinedload(SaleItem.product)
             )
             .filter(SaleInvoice.date >= from_date)
             .filter(SaleInvoice.date <= to_date)
             .all())
    
    invoices = query  # Load all with joined data

    returns = (
        db.query(SaleReturn)
        .options(joinedload(SaleReturn.items))
        .filter(SaleReturn.date >= from_date)
        .filter(SaleReturn.date <= to_date)
        .all()
    )
    returns_total = sum(_d(ret.total) for ret in returns)
    total_revenue = sum(_d(inv.total) for inv in invoices) - returns_total
    by_customer: dict[int, dict] = {}
    by_product: dict[int, dict] = {}
    
    for inv in invoices:
        # Customer data already loaded via joinedload
        cust_id = inv.customer_id or 0
        by_customer.setdefault(cust_id, {"name": "Walk-in", "total": Decimal("0"), "count": 0})
        if cust_id and inv.customer:
            by_customer[cust_id]["name"] = inv.customer.name
        by_customer[cust_id]["total"] += _d(inv.total)
        by_customer[cust_id]["count"] += 1
        
        for item in inv.items:
            # Product data already loaded via nested joinedload
            pid = item.product_id or 0
            by_product.setdefault(pid, {"name": "Unknown", "total": Decimal("0"), "qty": Decimal("0")})
            if item.product:
                by_product[pid]["name"] = item.product.name
            by_product[pid]["total"] += _d(item.line_total)
            by_product[pid]["qty"] += _d(item.quantity)

    # Returns reduce the same customer and product rows, so the parts add up to
    # total_revenue. A return can reference an invoice outside the window, so
    # load those invoices and any product names the return rows still need.
    invoice_by_id = {inv.id: inv for inv in invoices}
    missing_invoice_ids = {ret.sale_invoice_id for ret in returns} - invoice_by_id.keys()
    if missing_invoice_ids:
        for inv in (
            db.query(SaleInvoice)
            .options(joinedload(SaleInvoice.customer))
            .filter(SaleInvoice.id.in_(missing_invoice_ids))
        ):
            invoice_by_id[inv.id] = inv
    missing_product_ids = {
        item.product_id
        for ret in returns
        for item in ret.items
        if item.product_id and item.product_id not in by_product
    }
    product_names = (
        dict(db.query(Product.id, Product.name).filter(Product.id.in_(missing_product_ids)).all())
        if missing_product_ids
        else {}
    )

    for ret in returns:
        inv = invoice_by_id.get(ret.sale_invoice_id)
        cust_id = (inv.customer_id if inv else None) or 0
        customer = by_customer.setdefault(cust_id, {"name": "Walk-in", "total": Decimal("0"), "count": 0})
        if inv is not None and inv.customer_id and inv.customer:
            customer["name"] = inv.customer.name
        customer["total"] -= _d(ret.total)
        for item in ret.items:
            pid = item.product_id or 0
            product = by_product.setdefault(
                pid,
                {
                    "name": product_names.get(pid, "Unknown") if pid else "Unknown",
                    "total": Decimal("0"),
                    "qty": Decimal("0"),
                },
            )
            product["total"] -= _d(item.line_total)
            product["qty"] -= _d(item.quantity)

    return {
        "total_revenue": float(total_revenue),
        "returns_total": float(returns_total),
        "invoice_count": len(invoices),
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
    query = db.query(PurchaseInvoice).filter(PurchaseInvoice.date >= from_date).filter(PurchaseInvoice.date <= to_date)
    invoices = query.order_by(PurchaseInvoice.date.desc()).all()

    total_purchases = sum(_d(inv.total) for inv in invoices)
    by_supplier: dict[int, dict] = {}

    for inv in invoices:
        sid = inv.supplier_id or 0
        by_supplier.setdefault(sid, {"name": "Unknown", "total": Decimal("0"), "count": 0})
        supplier = db.get(Supplier, sid)
        if supplier:
            by_supplier[sid]["name"] = supplier.name
        by_supplier[sid]["total"] += _d(inv.total)
        by_supplier[sid]["count"] += 1

    return {
        "total_purchases": float(total_purchases),
        "invoice_count": len(invoices),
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
    products = db.query(Product).filter(Product.deleted_at.is_(None)).all()
    items = []
    for p in products:
        # Get or compute category name
        category_name = None
        if p.category_id:
            cat = db.get(Category, p.category_id)
            if cat:
                category_name = cat.name
        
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
