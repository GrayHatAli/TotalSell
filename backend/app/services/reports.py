from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.account import Account
from app.models.category import Category
from app.models.customer import Customer
from app.models.journal import JournalEntry, JournalLine
from app.models.inventory import InventoryLot, InventoryMovement
from app.models.payment import Payment
from app.models.product import Product, ProductPriceHistory
from app.models.purchase import PurchaseInvoice, PurchaseReturn
from app.models.sale import SaleInvoice, SaleItem, SaleReturn, SaleReturnItem
from app.models.supplier import Supplier
from app.services.inventory import serialize_lot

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


def get_customer_history_report(db: Session, customer: Customer, from_date: datetime, to_date: datetime) -> dict:
    """One customer's sale invoices in a window, with the returns taken off.

    Returns are filtered by their own date, so a credit note posted inside the
    window reduces the invoice even when that invoice is older.
    """
    return_groups = (
        db.query(SaleReturn.sale_invoice_id, SaleInvoice.number, SaleInvoice.date, func.sum(SaleReturn.total))
        .join(SaleInvoice, SaleInvoice.id == SaleReturn.sale_invoice_id)
        .filter(
            SaleInvoice.customer_id == customer.id,
            SaleReturn.date >= from_date,
            SaleReturn.date <= to_date,
        )
        .group_by(SaleReturn.sale_invoice_id, SaleInvoice.number, SaleInvoice.date)
        .all()
    )
    returns = {invoice_id: _rounded(total) for invoice_id, _number, _date, total in return_groups}
    invoices = (
        db.query(SaleInvoice)
        .filter(
            SaleInvoice.customer_id == customer.id,
            SaleInvoice.date >= from_date,
            SaleInvoice.date <= to_date,
        )
        .order_by(SaleInvoice.date.desc(), SaleInvoice.id.desc())
        .all()
    )

    rows = []
    total = Decimal("0")
    returned_total = Decimal("0")
    for invoice in invoices:
        invoice_total = _rounded(invoice.total)
        returned = returns.get(invoice.id, Decimal("0"))
        total += invoice_total
        returned_total += returned
        rows.append(
            {
                "invoice_id": invoice.id,
                "number": invoice.number,
                "date": invoice.date.isoformat(),
                "total": float(invoice_total),
                "returned": float(returned),
                "net": float(invoice_total - returned),
            }
        )

    # A return posted in the window can belong to an invoice dated before it.
    # Keep it in the totals instead of dropping it, and list it for the reader.
    listed = {invoice.id for invoice in invoices}
    outside = []
    for invoice_id, number, invoice_date, _total in return_groups:
        if invoice_id in listed:
            continue
        returned = returns[invoice_id]
        returned_total += returned
        outside.append(
            {
                "invoice_id": invoice_id,
                "number": number,
                "date": invoice_date.isoformat(),
                "returned": float(returned),
            }
        )
    outside.sort(key=lambda row: row["date"], reverse=True)

    return {
        "from_date": from_date.isoformat(),
        "to_date": to_date.isoformat(),
        "customer": {"id": customer.id, "name": customer.name},
        "invoice_count": len(rows),
        "total": float(total),
        "returned": float(returned_total),
        "net": float(total - returned_total),
        "invoices": rows,
        "out_of_range_returns": outside,
    }


def get_sales_by_category_report(db: Session, from_date: datetime, to_date: datetime) -> dict:
    """Revenue per product category, net of sale returns.

    A return can point at an invoice outside the window, so only the return
    date filters the second query.
    """
    by_category: dict[int, dict] = {}

    def bucket(category_id: int | None, name: str | None) -> dict:
        return by_category.setdefault(
            category_id or 0, {"name": name or "Uncategorized", "total": Decimal("0"), "qty": Decimal("0")}
        )

    for category_id, name, total, qty in (
        db.query(Product.category_id, Category.name, func.sum(SaleItem.line_total), func.sum(SaleItem.quantity))
        .join(SaleInvoice, SaleInvoice.id == SaleItem.invoice_id)
        .outerjoin(Product, Product.id == SaleItem.product_id)
        .outerjoin(Category, Category.id == Product.category_id)
        .filter(SaleInvoice.date >= from_date, SaleInvoice.date <= to_date)
        .group_by(Product.category_id, Category.name)
        .all()
    ):
        row = bucket(category_id, name)
        row["total"] += _rounded(total)
        row["qty"] += _rounded(qty)

    for category_id, name, total, qty in (
        db.query(
            Product.category_id, Category.name, func.sum(SaleReturnItem.line_total), func.sum(SaleReturnItem.quantity)
        )
        .join(SaleReturn, SaleReturn.id == SaleReturnItem.return_id)
        .outerjoin(Product, Product.id == SaleReturnItem.product_id)
        .outerjoin(Category, Category.id == Product.category_id)
        .filter(SaleReturn.date >= from_date, SaleReturn.date <= to_date)
        .group_by(Product.category_id, Category.name)
        .all()
    ):
        row = bucket(category_id, name)
        row["total"] -= _rounded(total)
        row["qty"] -= _rounded(qty)

    ordered = sorted(by_category.items(), key=lambda item: item[1]["total"], reverse=True)
    return {
        "from_date": from_date.isoformat(),
        "to_date": to_date.isoformat(),
        "total_revenue": float(sum((v["total"] for _, v in ordered), Decimal("0"))),
        "by_category": [
            {"category_id": key, "name": value["name"], "total": float(value["total"]), "quantity": float(value["qty"])}
            for key, value in ordered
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


def _aging_side(db: Session, as_of: datetime, invoice_model, party_model, reference_type: str) -> dict:
    """Outstanding invoices for one side, bucketed by how old they are.

    Only payments and returns dated on or before ``as_of`` reduce the balance,
    so re-running the report for an earlier day gives the balance of that day.
    """
    paid = (
        db.query(Payment.reference_id, func.sum(Payment.amount).label("paid"))
        .filter(Payment.reference_type == reference_type, Payment.date <= as_of)
        .group_by(Payment.reference_id)
        .subquery()
    )
    if reference_type == "SALE":
        returned = dict(
            db.query(SaleReturn.sale_invoice_id, func.sum(SaleReturn.total))
            .join(SaleInvoice, SaleInvoice.id == SaleReturn.sale_invoice_id)
            .filter(SaleReturn.date <= as_of, SaleInvoice.date <= as_of, SaleInvoice.payment_method == "credit")
            .group_by(SaleReturn.sale_invoice_id)
            .all()
        )
    else:
        returned = dict(
            db.query(PurchaseReturn.purchase_invoice_id, func.sum(PurchaseReturn.total))
            .join(PurchaseInvoice, PurchaseInvoice.id == PurchaseReturn.purchase_invoice_id)
            .filter(PurchaseReturn.date <= as_of, PurchaseInvoice.date <= as_of, PurchaseInvoice.payment_method == "credit")
            .group_by(PurchaseReturn.purchase_invoice_id)
            .all()
        )
    rows = (
        db.query(invoice_model, party_model.name, func.coalesce(paid.c.paid, 0))
        .outerjoin(party_model, party_model.id == invoice_model.customer_id if reference_type == "SALE" else party_model.id == invoice_model.supplier_id)
        .outerjoin(paid, paid.c.reference_id == invoice_model.id)
        # Cash and bank sales settle at posting, so only credit invoices owe money.
        .filter(invoice_model.date <= as_of, invoice_model.payment_method == "credit")
        .all()
    )

    parties: dict[int, dict] = {}
    for invoice, party_name, paid_amount in rows:
        outstanding = _rounded(_d(invoice.total) - _d(paid_amount) - _d(returned.get(invoice.id, 0)))
        if outstanding <= 0:
            continue
        age = (as_of - invoice.date.replace(tzinfo=as_of.tzinfo) if invoice.date.tzinfo is None else as_of - invoice.date).days
        bucket = "current" if age <= 0 else "days_1_30" if age <= 30 else "days_31_60" if age <= 60 else "days_61_90" if age <= 90 else "days_over_90"
        party_id = invoice.customer_id if reference_type == "SALE" else invoice.supplier_id
        row = parties.setdefault(party_id or 0, {
            "party_id": party_id,
            "name": party_name or "Walk-in",
            "total": Decimal("0"),
            "current": Decimal("0"),
            "days_1_30": Decimal("0"),
            "days_31_60": Decimal("0"),
            "days_61_90": Decimal("0"),
            "days_over_90": Decimal("0"),
        })
        if party_name:
            row["name"] = party_name
        row["total"] += outstanding
        row[bucket] += outstanding

    ordered = sorted(parties.values(), key=lambda p: p["total"], reverse=True)
    buckets = ["current", "days_1_30", "days_31_60", "days_61_90", "days_over_90"]
    return {
        "total": float(sum((p["total"] for p in ordered), Decimal("0"))),
        "buckets": {name: float(sum((p[name] for p in ordered), Decimal("0"))) for name in buckets},
        "parties": [
            {**{k: v for k, v in p.items() if k != "total"}, "total": float(p["total"]), **{b: float(p[b]) for b in buckets}}
            for p in ordered
        ],
    }


def get_aging_report(db: Session, as_of: datetime) -> dict:
    return {
        "as_of": as_of.isoformat(),
        "receivable": _aging_side(db, as_of, SaleInvoice, Customer, "SALE"),
        "payable": _aging_side(db, as_of, PurchaseInvoice, Supplier, "PURCHASE"),
    }


CASH_AND_BANK_CODES = ("1110", "1120")


def get_cash_flow_report(db: Session, from_date: datetime, to_date: datetime) -> dict:
    """Money that moved through the cash and bank accounts in a window.

    Read from the journal, so returns, reversals and manual entries are already
    netted. `opening_balance` carries everything posted before the window, which
    makes `closing_balance` agree with the trial balance for `to_date`.
    """
    accounts = (
        db.query(Account)
        .filter(Account.code.in_(CASH_AND_BANK_CODES))
        .order_by(Account.code)
        .all()
    )
    ids = [a.id for a in accounts]
    opening = {a.id: Decimal("0") for a in accounts}
    flows = {a.id: {"in": Decimal("0"), "out": Decimal("0")} for a in accounts}
    by_source: dict[str, dict[str, Decimal]] = {}

    if ids:
        for account_id, balance in (
            db.query(JournalLine.account_id, func.sum(JournalLine.debit - JournalLine.credit))
            .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
            .filter(JournalLine.account_id.in_(ids), JournalEntry.date < from_date)
            .group_by(JournalLine.account_id)
            .all()
        ):
            opening[account_id] = _rounded(balance)

        for account_id, reference_type, debit, credit in (
            db.query(
                JournalLine.account_id,
                JournalEntry.reference_type,
                func.sum(JournalLine.debit),
                func.sum(JournalLine.credit),
            )
            .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
            .filter(
                JournalLine.account_id.in_(ids),
                JournalEntry.date >= from_date,
                JournalEntry.date <= to_date,
            )
            .group_by(JournalLine.account_id, JournalEntry.reference_type)
            .all()
        ):
            money_in = _rounded(debit)
            money_out = _rounded(credit)
            flows[account_id]["in"] += money_in
            flows[account_id]["out"] += money_out
            row = by_source.setdefault(reference_type or "MANUAL", {"in": Decimal("0"), "out": Decimal("0")})
            row["in"] += money_in
            row["out"] += money_out

    total_opening = sum(opening.values(), Decimal("0"))
    total_in = sum((f["in"] for f in flows.values()), Decimal("0"))
    total_out = sum((f["out"] for f in flows.values()), Decimal("0"))
    return {
        "from_date": from_date.isoformat(),
        "to_date": to_date.isoformat(),
        "opening_balance": float(total_opening),
        "inflows": float(total_in),
        "outflows": float(total_out),
        "net_change": float(total_in - total_out),
        "closing_balance": float(total_opening + total_in - total_out),
        "accounts": [
            {
                "account_id": a.id,
                "code": a.code,
                "name": a.name,
                "opening": float(opening[a.id]),
                "inflows": float(flows[a.id]["in"]),
                "outflows": float(flows[a.id]["out"]),
                "closing": float(opening[a.id] + flows[a.id]["in"] - flows[a.id]["out"]),
            }
            for a in accounts
        ],
        "by_source": [
            {"reference_type": key, "inflow": float(value["in"]), "outflow": float(value["out"])}
            for key, value in sorted(
                by_source.items(), key=lambda item: item[1]["in"] + item[1]["out"], reverse=True
            )
        ],
    }


TAX_PAYABLE_CODE = "2120"
TAX_RECEIVABLE_CODE = "1150"


def get_tax_summary_report(db: Session, from_date: datetime, to_date: datetime) -> dict:
    """VAT charged on sales against VAT paid on purchases.

    Read from the two tax accounts, so sale and purchase returns and reversals
    reduce the figures without special cases. A negative `net_payable` is tax
    the shop can reclaim.
    """
    rows = (
        db.query(
            Account.code,
            Account.name,
            func.coalesce(func.sum(JournalLine.debit), 0),
            func.coalesce(func.sum(JournalLine.credit), 0),
        )
        .join(JournalLine, JournalLine.account_id == Account.id)
        .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
        .filter(Account.code.in_((TAX_PAYABLE_CODE, TAX_RECEIVABLE_CODE)))
        .filter(JournalEntry.date >= from_date, JournalEntry.date <= to_date)
        .group_by(Account.code, Account.name)
        .order_by(Account.code)
        .all()
    )

    collected = Decimal("0")
    paid = Decimal("0")
    accounts = []
    for code, name, debit, credit in rows:
        debit, credit = _rounded(debit), _rounded(credit)
        accounts.append({"code": code, "name": name, "debit": float(debit), "credit": float(credit)})
        if code == TAX_PAYABLE_CODE:
            collected = credit - debit
        else:
            paid = debit - credit

    return {
        "from_date": from_date.isoformat(),
        "to_date": to_date.isoformat(),
        "tax_collected": float(collected),
        "tax_paid": float(paid),
        "net_payable": float(collected - paid),
        "accounts": accounts,
    }


def get_stock_movements_report(
    db: Session, from_date: datetime, to_date: datetime, product_id: int | None = None
) -> dict:
    """Stock movements recorded in a window, with in/out totals."""
    query = (
        db.query(InventoryMovement, Product.name)
        .outerjoin(Product, Product.id == InventoryMovement.product_id)
        .filter(InventoryMovement.created_at >= from_date, InventoryMovement.created_at <= to_date)
    )
    if product_id is not None:
        query = query.filter(InventoryMovement.product_id == product_id)
    rows = query.order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc()).all()

    in_qty = out_qty = Decimal("0")
    movements = []
    for movement, product_name in rows:
        qty = _rounded(movement.quantity)
        if movement.movement_type == "IN":
            in_qty += qty
        elif movement.movement_type in ("OUT", "ADJ"):
            out_qty += qty
        movements.append(
            {
                "id": movement.id,
                "product_id": movement.product_id,
                "product_name": product_name or f"#{movement.product_id}",
                "movement_type": movement.movement_type,
                "quantity": float(qty),
                "unit_cost": float(_rounded(movement.unit_cost)),
                "value": float(_rounded(qty * _d(movement.unit_cost))),
                "reference_type": movement.reference_type,
                "reference_id": movement.reference_id,
                "note": movement.note,
                "created_at": movement.created_at.isoformat() if movement.created_at else None,
            }
        )

    return {
        "from_date": from_date.isoformat(),
        "to_date": to_date.isoformat(),
        "movement_count": len(movements),
        "in_quantity": float(in_qty),
        "out_quantity": float(out_qty),
        "net_quantity": float(in_qty - out_qty),
        "movements": movements,
    }


def get_inventory_report(db: Session) -> dict:
    # Lots are the authoritative on-hand quantity: they include sale returns
    # and stock adjustments that a plain IN/OUT movement sum misses.
    stock_by_product = dict(
        db.query(InventoryLot.product_id, func.coalesce(func.sum(InventoryLot.remaining_quantity), 0))
        .group_by(InventoryLot.product_id)
        .all()
    )
    value_by_product = dict(
        db.query(
            InventoryLot.product_id,
            func.coalesce(func.sum(InventoryLot.remaining_quantity * InventoryLot.unit_cost), 0),
        )
        .group_by(InventoryLot.product_id)
        .all()
    )
    # Open FIFO layers in one query so each row can show its lots without N+1.
    lots_by_product: dict[int, list[dict]] = {}
    for lot in (
        db.query(InventoryLot)
        .filter(InventoryLot.remaining_quantity > 0)
        .order_by(InventoryLot.product_id, InventoryLot.created_at, InventoryLot.id)
        .all()
    ):
        lots_by_product.setdefault(lot.product_id, []).append(serialize_lot(lot))
    # One join for the category name; resolving it per row was an N+1 query.
    products = (
        db.query(Product)
        .options(joinedload(Product.category))
        .filter(Product.deleted_at.is_(None))
        .order_by(Product.id)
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
            "stock_value": float(_rounded(value_by_product.get(p.id, 0))),
            "low_stock": p.min_stock is not None and stock < float(_d(p.min_stock)),
            "lots": lots_by_product.get(p.id, []),
        })
    return {
        "items": items,
        "low_stock_count": sum(1 for i in items if i["low_stock"]),
        "total_stock_value": float(sum((_d(i["stock_value"]) for i in items), Decimal("0"))),
    }


def get_expiry_report(db: Session, days: int) -> dict:
    """Open lots that are expired or expire within ``days`` days.

    Expiry is a calendar day stored at midnight UTC, so a lot is expired once
    that day is before today. Days left count whole days from today.
    """
    now = datetime.now(UTC)
    today = now.date()
    horizon = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=days)
    rows = (
        db.query(InventoryLot, Product)
        .join(Product, Product.id == InventoryLot.product_id)
        .filter(
            InventoryLot.remaining_quantity > 0,
            InventoryLot.expiry_date.isnot(None),
            InventoryLot.expiry_date <= horizon,
            Product.deleted_at.is_(None),
        )
        .order_by(InventoryLot.expiry_date, InventoryLot.id)
        .all()
    )
    items = []
    for lot, product in rows:
        expiry = lot.expiry_date
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=UTC)
        expiry_day = expiry.date()
        items.append(
            {
                "lot_id": lot.id,
                "name": product.name,
                "sku": product.sku,
                "batch_number": lot.batch_number,
                "expiry_date": lot.expiry_date.isoformat(),
                "remaining_quantity": float(_d(lot.remaining_quantity)),
                "days_left": (expiry_day - today).days,
                "expired": expiry_day < today,
            }
        )
    expired_count = sum(1 for i in items if i["expired"])
    return {
        "days": days,
        "expired_count": expired_count,
        "expiring_count": len(items) - expired_count,
        "items": items,
    }


def get_product_price_history_report(
    db: Session,
    product: Product,
    from_date: datetime | None,
    to_date: datetime | None,
) -> dict:
    """Purchase and sale price observations for one product."""
    query = db.query(ProductPriceHistory).filter(ProductPriceHistory.product_id == product.id)
    if from_date is not None:
        query = query.filter(ProductPriceHistory.effective_at >= from_date)
    if to_date is not None:
        query = query.filter(ProductPriceHistory.effective_at <= to_date)
    rows = query.order_by(ProductPriceHistory.effective_at.asc(), ProductPriceHistory.id.asc()).all()

    def _row(row: ProductPriceHistory) -> dict:
        return {
            "id": row.id,
            "date": row.effective_at.isoformat() if row.effective_at else None,
            "price": float(_rounded(row.price)),
            "source_type": row.source_type,
            "source_id": row.source_id,
        }

    purchase_history = [_row(r) for r in rows if r.price_type == "purchase"]
    sale_history = [_row(r) for r in rows if r.price_type == "sale"]
    return {
        "from_date": from_date.isoformat() if from_date else None,
        "to_date": to_date.isoformat() if to_date else None,
        "product": {
            "id": product.id,
            "name": product.name,
            "sku": product.sku,
            "unit": product.unit,
            "cost_price": float(_d(product.cost_price)),
            "sale_price": float(_d(product.sale_price)),
        },
        "purchase_history": purchase_history,
        "sale_history": sale_history,
    }


def get_product_stock_history_report(
    db: Session,
    product: Product,
    from_date: datetime | None,
    to_date: datetime | None,
) -> dict:
    """Running stock balance for one product from its inventory movements.

    IN adds stock; OUT and ADJ remove it (the only adjustment flow is
    shrinkage). ``opening_quantity`` sums everything recorded before the
    window so ``closing_quantity`` is the balance at the window end.
    """
    def signed(movement_type: str, qty: Decimal) -> Decimal:
        return qty if movement_type == "IN" else -qty

    opening = Decimal("0")
    if from_date is not None:
        prior = (
            db.query(InventoryMovement)
            .filter(
                InventoryMovement.product_id == product.id,
                InventoryMovement.created_at < from_date,
            )
            .all()
        )
        opening = sum((signed(m.movement_type, _rounded(m.quantity)) for m in prior), Decimal("0"))

    query = db.query(InventoryMovement).filter(InventoryMovement.product_id == product.id)
    if from_date is not None:
        query = query.filter(InventoryMovement.created_at >= from_date)
    if to_date is not None:
        query = query.filter(InventoryMovement.created_at <= to_date)
    rows = query.order_by(InventoryMovement.created_at.asc(), InventoryMovement.id.asc()).all()

    balance = opening
    points = []
    for movement in rows:
        qty = _rounded(movement.quantity)
        change = signed(movement.movement_type, qty)
        balance += change
        points.append(
            {
                "id": movement.id,
                "date": movement.created_at.isoformat() if movement.created_at else None,
                "movement_type": movement.movement_type,
                "quantity_change": float(change),
                "quantity": float(qty),
                "balance": float(balance),
                "unit_cost": float(_rounded(movement.unit_cost)),
                "reference_type": movement.reference_type,
                "reference_id": movement.reference_id,
                "note": movement.note,
            }
        )

    return {
        "from_date": from_date.isoformat() if from_date else None,
        "to_date": to_date.isoformat() if to_date else None,
        "product": {"id": product.id, "name": product.name, "sku": product.sku, "unit": product.unit},
        "opening_quantity": float(opening),
        "closing_quantity": float(balance),
        "net_change": float(balance - opening),
        "movement_count": len(points),
        "points": points,
    }
