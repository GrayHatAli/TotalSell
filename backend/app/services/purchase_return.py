"""Purchase return (supplier credit note) workflow.

Mirrors the sale return: goods leave stock, and the purchase journal's
inventory, tax, discount and settlement legs are reversed. Stock is taken from
the original purchase invoice's own FIFO lots, so the inventory credit equals
the cost that actually entered stock.
"""
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.inventory import InventoryLot, InventoryMovement, LotAllocation
from app.models.journal import JournalEntry, JournalLine
from app.models.purchase import PurchaseInvoice, PurchaseItem, PurchaseReturn, PurchaseReturnItem
from app.models.user import AuditLog
from app.schemas.purchase import PurchaseReturnCreate
from app.services.invoice import InvoiceError, _d, _get_account, _next_number, _round
from app.services.periods import ensure_period_open


def _consume_invoice_lots(
    db: Session, invoice_id: int, product_id: int, quantity: Decimal, return_id: int
) -> Decimal:
    """Take ``quantity`` back out of this purchase invoice's lots.

    Newest lot first, so a partial return reverses the most recent receipt and
    the returned cost always matches what the pitch posted to inventory.
    """
    lots = (
        db.query(InventoryLot)
        .filter(
            InventoryLot.product_id == product_id,
            InventoryLot.source_type == "PURCHASE_INVOICE",
            InventoryLot.source_id == invoice_id,
            InventoryLot.remaining_quantity > 0,
        )
        .order_by(InventoryLot.id.desc())
        .with_for_update()
        .all()
    )
    available = sum((_d(lot.remaining_quantity) for lot in lots), Decimal("0"))
    if quantity > available:
        raise InvoiceError(
            f"Cannot return more than remaining stock for product {product_id}: "
            f"requested {_round(quantity)}, returnable {_round(available)}"
        )

    remaining = quantity
    cost = Decimal("0")
    for lot in lots:
        if remaining <= 0:
            break
        take = min(_d(lot.remaining_quantity), remaining)
        lot.remaining_quantity = _d(lot.remaining_quantity) - take
        cost += take * _d(lot.unit_cost)
        db.add(
            LotAllocation(
                lot_id=lot.id,
                product_id=product_id,
                quantity=take,
                unit_cost=lot.unit_cost,
                reference_type="PURCHASE_RETURN",
                reference_id=return_id,
            )
        )
        remaining -= take
    return _round(cost)


def create_purchase_return(
    db: Session, invoice_id: int, payload: PurchaseReturnCreate, user_id: int | None = None
) -> PurchaseReturn:
    invoice = db.get(PurchaseInvoice, invoice_id)
    if invoice is None:
        raise InvoiceError(f"Purchase invoice {invoice_id} not found")
    ensure_period_open(db, payload.date or datetime.now(UTC))

    purchase_items = db.query(PurchaseItem).filter(PurchaseItem.invoice_id == invoice_id).all()
    received: dict[int, Decimal] = {}
    for item in purchase_items:
        if item.product_id is not None:
            received[item.product_id] = received.get(item.product_id, Decimal("0")) + _d(item.quantity)

    returned_rows = (
        db.query(PurchaseReturnItem.product_id, func.sum(PurchaseReturnItem.quantity))
        .join(PurchaseReturn, PurchaseReturn.id == PurchaseReturnItem.return_id)
        .filter(PurchaseReturn.purchase_invoice_id == invoice_id)
        .group_by(PurchaseReturnItem.product_id)
        .all()
    )
    already_returned: dict[int, Decimal] = {pid: _d(qty) for pid, qty in returned_rows}

    for item in payload.items:
        if item.product_id not in received:
            raise InvoiceError(f"Product {item.product_id} is not on invoice {invoice.number}")
        returnable = received[item.product_id] - already_returned.get(item.product_id, Decimal("0"))
        if _d(item.quantity) > returnable:
            raise InvoiceError(
                f"Cannot return more than purchased for product {item.product_id}: "
                f"requested {_round(_d(item.quantity))}, returnable {_round(returnable)}"
            )

    header_tax_applies = (
        _d(invoice.tax_amount) > 0
        and bool(purchase_items)
        and all(_d(i.tax_pct) == 0 for i in purchase_items)
    )

    ret = PurchaseReturn(
        number=_next_number(db, "purchase_return"),
        purchase_invoice_id=invoice_id,
        date=payload.date or datetime.now(UTC),
        reason=payload.reason,
        created_by=user_id,
    )
    db.add(ret)
    db.flush()

    subtotal = Decimal("0")
    tax_total = Decimal("0")
    discount_total = Decimal("0")
    transfer_items: list[dict] = []
    for item in payload.items:
        product_id = item.product_id
        qty = _d(item.quantity)
        purchase_item = (
            db.query(PurchaseItem)
            .filter(PurchaseItem.invoice_id == invoice_id, PurchaseItem.product_id == product_id)
            .first()
        )
        if purchase_item is None:
            raise InvoiceError(f"Product {product_id} is not on invoice {invoice.number}")
        tax_pct = _d(purchase_item.tax_pct)

        # Inventory leaves at the cost of the lots actually consumed, so the
        # journal credit always equals the FIFO cost that entered stock.
        gross = _consume_invoice_lots(db, invoice_id, product_id, qty, ret.id)
        unit_cost = _round(gross / qty) if qty > 0 else Decimal("0")
        line_discount = _round(gross * _d(purchase_item.discount_pct) / Decimal("100"))
        net_line = gross - line_discount
        header_discount = _round(net_line * _d(invoice.discount_pct) / Decimal("100"))
        net = net_line - header_discount
        if header_tax_applies:
            # The purchase taxed net_goods after the invoice discount, so the
            # return must use the same discounted base.
            tax = _round(net * _d(invoice.tax_pct) / Decimal("100"))
        else:
            tax = _round(net_line * tax_pct / Decimal("100"))

        db.add(
            InventoryMovement(
                product_id=product_id,
                movement_type="OUT",
                quantity=qty,
                unit_cost=unit_cost,
                reference_type="PURCHASE_RETURN",
                reference_id=ret.id,
                note=f"Purchase return {ret.number}",
            )
        )
        transfer_items.append(
            {
                "product_id": product_id,
                "quantity": qty,
                "unit_cost": unit_cost,
                "note": f"Purchase return {ret.number}",
            }
        )

        subtotal += net
        tax_total += tax
        discount_total += line_discount + header_discount
        db.add(
            PurchaseReturnItem(
                return_id=ret.id,
                product_id=product_id,
                quantity=qty,
                unit_cost=unit_cost,
                tax_pct=tax_pct,
                line_total=_round(gross),
            )
        )

    ret.subtotal = _round(subtotal)
    ret.tax_amount = _round(tax_total)
    ret.total = _round(subtotal + tax_total)

    je = JournalEntry(
        date=ret.date,
        description=f"Purchase return {ret.number}",
        reference_type="PURCHASE_RETURN",
        reference_id=ret.id,
        created_by=user_id,
    )
    db.add(je)
    db.flush()

    # Reverse the purchase: inventory and tax leave the books, the discounts
    # we took are given back, and the supplier is debited what they owe us.
    credits = []
    if ret.subtotal > 0 or discount_total > 0:
        inventory_cost = _round(ret.subtotal + discount_total)
        credits.append((_get_account(db, "1140"), Decimal("0"), inventory_cost))
    if tax_total > 0:
        credits.append((_get_account(db, "1150"), Decimal("0"), _round(tax_total)))

    debits = []
    if discount_total > 0:
        debits.append((_get_account(db, "5300"), _round(discount_total), Decimal("0")))
    if invoice.payment_method == "bank":
        settlement = _get_account(db, "1120")
    elif invoice.payment_method == "cash":
        settlement = _get_account(db, "1110")
    else:
        settlement = _get_account(db, "2110")
    debits.append((settlement, ret.total, Decimal("0")))

    for account, debit, credit in debits + credits:
        db.add(JournalLine(entry_id=je.id, account_id=account.id, debit=debit, credit=credit))
    ret.journal_entry_id = je.id

    from app.services.stock_transfer import create_auto_transfer

    create_auto_transfer(
        db,
        "OUT",
        "PURCHASE_RETURN",
        ret.id,
        ret.date,
        invoice.number,
        transfer_items,
        user_id,
        document_number=ret.number,
    )

    db.add(
        AuditLog(
            actor_user_id=user_id,
            action="purchase_return_created",
            details=(
                f"return_id={ret.id} number={ret.number} invoice_id={invoice_id} "
                f"total={ret.total}"
            ),
            created_at=datetime.now(UTC),
        )
    )
    db.commit()
    db.refresh(ret)
    return ret
