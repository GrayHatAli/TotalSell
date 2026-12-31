"""Warehouse entry/exit transfers (حواله انبار).

Manual transfers move stock through the FIFO lots and post a balanced journal
(debit 1140 / credit 5200 for entry, the reverse for exit). Transfers created
automatically from purchase and sale invoices only mirror the stock effect
that the invoice already posted, so they never move stock or post journals
themselves.
"""
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.business_profile import BusinessProfile
from app.models.inventory import (
    InventoryLot,
    InventoryMovement,
    LotAllocation,
    StockTransfer,
    StockTransferItem,
    Warehouse,
)
from app.models.journal import JournalEntry, JournalLine
from app.models.product import Product
from app.models.user import AuditLog
from app.services.invoice import (
    InvoiceError,
    _consume_lots_fifo,
    _d,
    _get_account,
    _next_number,
    _post_balanced_journal,
    _round,
)
from app.services.periods import ensure_period_open

TRANSFER_REFERENCE = "STOCK_TRANSFER"


def get_default_warehouse(db: Session) -> Warehouse:
    warehouse = (
        db.query(Warehouse)
        .filter(Warehouse.deleted_at.is_(None), Warehouse.active.is_(True))
        .order_by(Warehouse.id)
        .first()
    )
    if warehouse is None:
        warehouse = Warehouse(name="Main warehouse", active=True)
        db.add(warehouse)
        db.flush()
    return warehouse


def resolve_warehouse(db: Session, warehouse_id: int | None) -> Warehouse:
    if warehouse_id is None:
        return get_default_warehouse(db)
    warehouse = db.get(Warehouse, warehouse_id)
    if warehouse is None or warehouse.deleted_at is not None:
        raise InvoiceError(f"Warehouse {warehouse_id} not found")
    if not warehouse.active:
        raise InvoiceError(f"Warehouse {warehouse_id} is not active")
    return warehouse


AUTO_TRANSFER_SETTING = {
    "PURCHASE_INVOICE": "auto_stock_in_from_purchases",
    "SALE_INVOICE": "auto_stock_out_from_sales",
    "SALE_RETURN": "auto_stock_in_from_sale_returns",
    "PURCHASE_RETURN": "auto_stock_out_from_purchase_returns",
}

SOURCE_LABEL = {
    "PURCHASE_INVOICE": "Purchase invoice",
    "SALE_INVOICE": "Sale invoice",
    "SALE_RETURN": "Sale return",
    "PURCHASE_RETURN": "Purchase return",
}


def auto_transfer_enabled(db: Session, source_type: str) -> bool:
    profile = db.get(BusinessProfile, 1)
    if profile is None:
        return True
    setting = AUTO_TRANSFER_SETTING[source_type]
    return bool(getattr(profile, setting))


def create_auto_transfer(
    db: Session,
    transfer_type: str,
    source_type: str,
    source_id: int,
    date: datetime,
    reference_number: str | None,
    items: list[dict],
    user_id: int | None = None,
    document_number: str | None = None,
) -> StockTransfer | None:
    """Create the document that mirrors an invoice or return stock effect.

    Returns None when the matching setting in the business profile is off or
    the document has no physical stock lines.
    """
    if not items or not auto_transfer_enabled(db, source_type):
        return None
    warehouse = get_default_warehouse(db)
    series = "stock_transfer_in" if transfer_type == "IN" else "stock_transfer_out"
    label = SOURCE_LABEL[source_type]
    number = document_number or reference_number
    transfer = StockTransfer(
        number=_next_number(db, series),
        transfer_type=transfer_type,
        date=date,
        warehouse_id=warehouse.id,
        source_type=source_type,
        source_id=source_id,
        reference_number=reference_number,
        note=f"{label} {number}" if number else label,
        created_by=user_id,
    )
    db.add(transfer)
    db.flush()
    for item in items:
        db.add(
            StockTransferItem(
                transfer_id=transfer.id,
                product_id=item["product_id"],
                quantity=_d(item["quantity"]),
                unit_cost=_d(item.get("unit_cost") or 0),
                batch_number=(item.get("batch_number") or "").strip() or None,
                expiry_date=item.get("expiry_date"),
                note=item.get("note"),
            )
        )
    return transfer


def _apply_items(db: Session, transfer: StockTransfer, items: list[dict], user_id: int | None) -> None:
    """Post the stock and journal effect of a manual transfer's lines."""
    total_cost = Decimal("0")
    for item in items:
        product = db.get(Product, item["product_id"])
        if product is None:
            raise InvoiceError(f"Product {item['product_id']} not found")
        if product.deleted_at is not None or not product.active:
            raise InvoiceError(f"Product {item['product_id']} is not active")
        if product.product_type != "physical":
            raise InvoiceError(f"Product {item['product_id']} is not a physical product")
        qty = _d(item["quantity"])
        batch_number = (item.get("batch_number") or "").strip() or None
        expiry_date = item.get("expiry_date")

        if transfer.transfer_type == "IN":
            unit_cost = _round(_d(item.get("unit_cost") or 0))
            db.add(
                InventoryLot(
                    product_id=product.id,
                    source_type=TRANSFER_REFERENCE,
                    source_id=transfer.id,
                    received_quantity=qty,
                    remaining_quantity=qty,
                    unit_cost=unit_cost,
                    batch_number=batch_number,
                    expiry_date=expiry_date,
                )
            )
            db.add(
                InventoryMovement(
                    product_id=product.id,
                    movement_type="IN",
                    quantity=qty,
                    unit_cost=unit_cost,
                    reference_type=TRANSFER_REFERENCE,
                    reference_id=transfer.id,
                    note=f"Stock transfer {transfer.number}",
                )
            )
            line_cost = _round(qty * unit_cost)
        else:
            line_cost = _consume_lots_fifo(db, product.id, qty, TRANSFER_REFERENCE, transfer.id)
            unit_cost = _round(line_cost / qty) if qty > 0 else Decimal("0")
            db.add(
                InventoryMovement(
                    product_id=product.id,
                    movement_type="OUT",
                    quantity=qty,
                    unit_cost=unit_cost,
                    reference_type=TRANSFER_REFERENCE,
                    reference_id=transfer.id,
                    note=f"Stock transfer {transfer.number}",
                )
            )
        db.add(
            StockTransferItem(
                transfer_id=transfer.id,
                product_id=product.id,
                quantity=qty,
                unit_cost=unit_cost,
                batch_number=batch_number,
                expiry_date=expiry_date,
                note=item.get("note"),
            )
        )
        total_cost += line_cost

    total_cost = _round(total_cost)
    if total_cost > 0:
        inventory = _get_account(db, "1140")
        contra = _get_account(db, "5200")
        if transfer.transfer_type == "IN":
            lines = [(inventory, total_cost, Decimal("0")), (contra, Decimal("0"), total_cost)]
        else:
            lines = [(contra, total_cost, Decimal("0")), (inventory, Decimal("0"), total_cost)]
        entry = JournalEntry(
            date=transfer.date,
            description=f"{'Entry' if transfer.transfer_type == 'IN' else 'Exit'} stock transfer {transfer.number}",
            reference_type=TRANSFER_REFERENCE,
            reference_id=transfer.id,
            created_by=user_id,
        )
        db.add(entry)
        db.flush()
        _post_balanced_journal(db, entry, lines, f"Stock transfer {transfer.number}")
        transfer.journal_entry_id = entry.id


def _revert_transfer(db: Session, transfer: StockTransfer, user_id: int | None) -> None:
    """Reverse a manual transfer's stock and journal before re-posting it."""
    if transfer.journal_entry_id:
        old = db.get(JournalEntry, transfer.journal_entry_id)
        if old is not None:
            ensure_period_open(db, old.date)
            reversal = JournalEntry(
                date=old.date,
                description=f"Reversal of stock transfer {transfer.number}",
                reference_type="REVERSAL",
                reference_id=old.id,
                created_by=user_id,
            )
            db.add(reversal)
            db.flush()
            for line in db.query(JournalLine).filter(JournalLine.entry_id == old.id).all():
                db.add(
                    JournalLine(
                        entry_id=reversal.id,
                        account_id=line.account_id,
                        debit=line.credit,
                        credit=line.debit,
                    )
                )
    if transfer.transfer_type == "IN":
        lots = (
            db.query(InventoryLot)
            .filter(InventoryLot.source_type == TRANSFER_REFERENCE, InventoryLot.source_id == transfer.id)
            .all()
        )
        for lot in lots:
            if _d(lot.remaining_quantity) != _d(lot.received_quantity):
                raise InvoiceError("Cannot edit this transfer because its stock has already been used")
            if db.query(LotAllocation).filter(LotAllocation.lot_id == lot.id).first() is not None:
                raise InvoiceError("Cannot edit this transfer because its stock has already been used")
        for lot in lots:
            db.delete(lot)
    else:
        allocations = (
            db.query(LotAllocation)
            .filter(LotAllocation.reference_type == TRANSFER_REFERENCE, LotAllocation.reference_id == transfer.id)
            .all()
        )
        for allocation in allocations:
            lot = db.get(InventoryLot, allocation.lot_id)
            if lot is not None:
                lot.remaining_quantity = _d(lot.remaining_quantity) + _d(allocation.quantity)
            db.delete(allocation)
    db.query(InventoryMovement).filter(
        InventoryMovement.reference_type == TRANSFER_REFERENCE,
        InventoryMovement.reference_id == transfer.id,
    ).delete(synchronize_session=False)
    db.query(StockTransferItem).filter(StockTransferItem.transfer_id == transfer.id).delete(
        synchronize_session=False
    )
    db.flush()


def _normalize_items(items) -> list[dict]:
    result = []
    for item in items:
        if hasattr(item, "model_dump"):
            result.append(item.model_dump())
        else:
            result.append(dict(item))
    return result


def create_stock_transfer(db: Session, payload, user_id: int | None = None) -> StockTransfer:
    data = payload.model_dump() if hasattr(payload, "model_dump") else dict(payload)
    items = _normalize_items(data.pop("items"))
    transfer_date = data.get("date") or datetime.now(UTC)
    ensure_period_open(db, transfer_date)
    warehouse = resolve_warehouse(db, data.get("warehouse_id"))
    transfer_type = data["transfer_type"]
    series = "stock_transfer_in" if transfer_type == "IN" else "stock_transfer_out"
    transfer = StockTransfer(
        number=_next_number(db, series),
        transfer_type=transfer_type,
        date=transfer_date,
        warehouse_id=warehouse.id,
        source_type="MANUAL",
        reference_number=data.get("reference_number"),
        note=data.get("note"),
        created_by=user_id,
    )
    db.add(transfer)
    db.flush()
    _apply_items(db, transfer, items, user_id)
    db.add(
        AuditLog(
            actor_user_id=user_id,
            action="stock_transfer_created",
            details=f"transfer_id={transfer.id} number={transfer.number} type={transfer_type}",
            created_at=datetime.now(UTC),
        )
    )
    db.commit()
    db.refresh(transfer)
    return transfer


def update_stock_transfer(db: Session, transfer_id: int, payload, user_id: int | None = None) -> StockTransfer:
    transfer = db.get(StockTransfer, transfer_id)
    if transfer is None:
        raise InvoiceError(f"Stock transfer {transfer_id} not found")
    data = payload.model_dump(exclude_unset=True) if hasattr(payload, "model_dump") else dict(payload)
    items_raw = data.pop("items", None)
    if "warehouse_id" in data:
        transfer.warehouse_id = resolve_warehouse(db, data["warehouse_id"]).id
    if "date" in data and data["date"] is not None:
        ensure_period_open(db, data["date"])
        transfer.date = data["date"]
    if "reference_number" in data:
        transfer.reference_number = data["reference_number"]
    if "note" in data:
        transfer.note = data["note"]

    if transfer.source_type != "MANUAL":
        # Automatic documents mirror an invoice; only header metadata is editable.
        if items_raw:
            raise InvoiceError("This transfer was created from an invoice; its items cannot be edited")
        db.commit()
        db.refresh(transfer)
        return transfer

    ensure_period_open(db, transfer.date)
    if items_raw is None:
        # Header-only edit: stock and journal amounts stay the same, so a
        # transfer whose stock was already consumed can still be edited.
        if "date" in data and data["date"] is not None and transfer.journal_entry_id:
            journal = db.get(JournalEntry, transfer.journal_entry_id)
            if journal is not None and journal.date != transfer.date:
                ensure_period_open(db, journal.date)
                journal.date = transfer.date
        db.add(
            AuditLog(
                actor_user_id=user_id,
                action="stock_transfer_updated",
                details=f"transfer_id={transfer.id} number={transfer.number}",
                created_at=datetime.now(UTC),
            )
        )
        db.commit()
        db.refresh(transfer)
        return transfer

    items = _normalize_items(items_raw)
    if not items:
        raise InvoiceError("A stock transfer needs at least one item")
    _revert_transfer(db, transfer, user_id)
    _apply_items(db, transfer, items, user_id)
    db.add(
        AuditLog(
            actor_user_id=user_id,
            action="stock_transfer_updated",
            details=f"transfer_id={transfer.id} number={transfer.number}",
            created_at=datetime.now(UTC),
        )
    )
    db.commit()
    db.refresh(transfer)
    return transfer


def delete_stock_transfer(db: Session, transfer_id: int, user_id: int | None = None) -> None:
    transfer = db.get(StockTransfer, transfer_id)
    if transfer is None:
        raise InvoiceError(f"Stock transfer {transfer_id} not found")
    if transfer.source_type != "MANUAL":
        raise InvoiceError("A transfer created from an invoice cannot be deleted")
    ensure_period_open(db, transfer.date)
    _revert_transfer(db, transfer, user_id)
    number = transfer.number
    db.query(StockTransferItem).filter(StockTransferItem.transfer_id == transfer.id).delete(
        synchronize_session=False
    )
    db.delete(transfer)
    db.add(
        AuditLog(
            actor_user_id=user_id,
            action="stock_transfer_deleted",
            details=f"transfer_id={transfer_id} number={number}",
            created_at=datetime.now(UTC),
        )
    )
    db.commit()


def serialize_transfer(db: Session, transfer: StockTransfer) -> dict:
    items = []
    for item in sorted(transfer.items, key=lambda i: i.id or 0):
        product = db.get(Product, item.product_id) if item.product_id else None
        items.append(
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": product.name if product else None,
                "quantity": float(item.quantity),
                "unit_cost": float(item.unit_cost),
                "batch_number": item.batch_number,
                "expiry_date": item.expiry_date.isoformat() if item.expiry_date else None,
                "note": item.note,
            }
        )
    return {
        "id": transfer.id,
        "number": transfer.number,
        "transfer_type": transfer.transfer_type,
        "date": transfer.date.isoformat() if transfer.date else None,
        "warehouse_id": transfer.warehouse_id,
        "warehouse_name": transfer.warehouse.name if transfer.warehouse else None,
        "source_type": transfer.source_type,
        "source_id": transfer.source_id,
        "reference_number": transfer.reference_number,
        "note": transfer.note,
        "journal_entry_id": transfer.journal_entry_id,
        "created_at": transfer.created_at.isoformat() if transfer.created_at else None,
        "updated_at": transfer.updated_at.isoformat() if transfer.updated_at else None,
        "items": items,
    }
