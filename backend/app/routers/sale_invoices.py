from collections import defaultdict
from decimal import Decimal

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.inventory import InventoryLot, LotAllocation
from app.models.sale import SaleInvoice, SaleReturn
from app.schemas.common import ok
from app.schemas.invoice import SaleItemResponse
from app.schemas.sale import SaleInvoiceCreate, SaleReturnCreate, SaleReturnResponse, SaleInvoiceResponse
from app.services.auth import get_current_user
from app.services.invoice import create_sale_invoice
from app.services.sale_return import create_sale_return

router = APIRouter(prefix="/sale-invoices", tags=["sale-invoices"])


def _to_response(invoice: SaleInvoice, db: Session | None = None) -> dict:
    base = {c.name: getattr(invoice, c.name) for c in SaleInvoice.__table__.columns}
    data = SaleInvoiceResponse(**base).model_dump(mode="json")
    lots_by_product: dict[int, list[InventoryLot]] = defaultdict(list)
    if db is not None:
        # FIFO allocations are written per product in line order, so popping
        # allocations per product pairs them with the lines that consumed them.
        rows = (
            db.query(LotAllocation, InventoryLot)
            .join(InventoryLot, LotAllocation.lot_id == InventoryLot.id)
            .filter(LotAllocation.reference_type == "SALE_INVOICE", LotAllocation.reference_id == invoice.id)
            .order_by(LotAllocation.id)
            .all()
        )
        for alloc, lot in rows:
            lots_by_product[alloc.product_id].append((alloc, lot))
    items = []
    for item in sorted(invoice.items, key=lambda i: i.id):
        row = SaleItemResponse.model_validate(item).model_dump(mode="json")
        queue = lots_by_product.get(item.product_id) if item.product_id else None
        lots = []
        consumed = Decimal("0")
        while queue and consumed < Decimal(str(item.quantity)):
            alloc, lot = queue.pop(0)
            consumed += Decimal(str(alloc.quantity))
            lots.append(
                {
                    "batch_number": lot.batch_number,
                    "expiry_date": lot.expiry_date.isoformat() if lot.expiry_date else None,
                }
            )
        row["lots"] = lots
        items.append(row)
    data["items"] = items
    return data


@router.get("")
def list_sale_invoices(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = None,
    customer_id: int | None = None,
    payment_status: str | None = None,
):
    query = db.query(SaleInvoice)
    if search:
        like = f"%{search}%"
        query = query.filter(or_(SaleInvoice.number.ilike(like), SaleInvoice.reference_number.ilike(like)))
    if customer_id is not None:
        query = query.filter(SaleInvoice.customer_id == customer_id)
    if payment_status is not None:
        query = query.filter(SaleInvoice.payment_status == payment_status)
    query = query.order_by(SaleInvoice.date.desc())
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    results = []
    for inv in items:
        results.append(_to_response(inv))
    return ok(results, meta={"page": page, "page_size": page_size, "total": total})


@router.post("")
def create_sale_invoice_endpoint(
    payload: SaleInvoiceCreate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    if idempotency_key and not payload.idempotency_key:
        payload.idempotency_key = idempotency_key
    try:
        invoice = create_sale_invoice(db, payload, user_id=getattr(_user, "id", None))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    data = _to_response(invoice)
    data["items"] = []
    return ok(data, meta={"id": invoice.id})


@router.get("/{invoice_id}")
def get_sale_invoice(invoice_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    invoice = db.get(SaleInvoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Sale invoice not found")
    return ok(_to_response(invoice, db))


@router.post("/{invoice_id}/returns")
def create_sale_return_endpoint(
    invoice_id: int,
    payload: SaleReturnCreate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    """Credit note: reverse revenue/tax/COGS and restock returned goods."""
    try:
        ret = create_sale_return(db, invoice_id, payload, user_id=getattr(_user, "id", None))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    data = SaleReturnResponse.model_validate(ret).model_dump(mode="json")
    return ok(data, meta={"id": ret.id})


@router.get("/{invoice_id}/returns")
def list_sale_returns(invoice_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    returns = (
        db.query(SaleReturn)
        .filter(SaleReturn.sale_invoice_id == invoice_id)
        .order_by(SaleReturn.id)
        .all()
    )
    return ok([SaleReturnResponse.model_validate(r).model_dump(mode="json") for r in returns])
