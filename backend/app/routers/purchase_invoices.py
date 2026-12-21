from collections import defaultdict

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.inventory import InventoryLot
from app.models.purchase import PurchaseInvoice, PurchaseReturn
from app.schemas.common import ok
from app.schemas.invoice import PurchaseItemResponse
from app.schemas.purchase import (
    PurchaseInvoiceCreate,
    PurchaseInvoiceResponse,
    PurchaseReturnCreate,
    PurchaseReturnResponse,
)
from app.services.auth import get_current_user
from app.services.invoice import create_purchase_invoice
from app.services.purchase_return import create_purchase_return

router = APIRouter(prefix="/purchase-invoices", tags=["purchase-invoices"])


def _to_response(invoice: PurchaseInvoice, db: Session | None = None) -> dict:
    base = {c.name: getattr(invoice, c.name) for c in PurchaseInvoice.__table__.columns}
    data = PurchaseInvoiceResponse(**base).model_dump(mode="json")
    lots_by_product: dict[int, list[InventoryLot]] = defaultdict(list)
    if db is not None:
        # Each purchase line creates one lot in the same order, so lots are
        # paired with lines per product in insertion order.
        lots = (
            db.query(InventoryLot)
            .filter(InventoryLot.source_type == "PURCHASE_INVOICE", InventoryLot.source_id == invoice.id)
            .order_by(InventoryLot.id)
            .all()
        )
        for lot in lots:
            lots_by_product[lot.product_id].append(lot)
    items = []
    for item in sorted(invoice.items, key=lambda i: i.id):
        row = PurchaseItemResponse.model_validate(item).model_dump(mode="json")
        queue = lots_by_product.get(item.product_id) if item.product_id else None
        if queue:
            lot = queue.pop(0)
            row["batch_number"] = lot.batch_number
            row["expiry_date"] = lot.expiry_date.isoformat() if lot.expiry_date else None
        items.append(row)
    data["items"] = items
    return data


@router.get("")
def list_purchase_invoices(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = None,
    supplier_id: int | None = None,
    payment_status: str | None = None,
):
    query = db.query(PurchaseInvoice)
    if search:
        like = f"%{search}%"
        query = query.filter(or_(PurchaseInvoice.number.ilike(like), PurchaseInvoice.reference_number.ilike(like)))
    if supplier_id is not None:
        query = query.filter(PurchaseInvoice.supplier_id == supplier_id)
    if payment_status is not None:
        query = query.filter(PurchaseInvoice.payment_status == payment_status)
    query = query.order_by(PurchaseInvoice.date.desc())
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    results = []
    for inv in items:
        results.append(_to_response(inv))
    return ok(results, meta={"page": page, "page_size": page_size, "total": total})


@router.post("")
def create_purchase_invoice_endpoint(
    payload: PurchaseInvoiceCreate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    if idempotency_key and not payload.idempotency_key:
        payload.idempotency_key = idempotency_key
    try:
        invoice = create_purchase_invoice(db, payload, user_id=getattr(_user, "id", None))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    data = _to_response(invoice)
    data["items"] = []
    return ok(data, meta={"id": invoice.id})


@router.get("/{invoice_id}")
def get_purchase_invoice(invoice_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    invoice = db.get(PurchaseInvoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Purchase invoice not found")
    return ok(_to_response(invoice, db))


@router.post("/{invoice_id}/returns")
def create_purchase_return_endpoint(
    invoice_id: int,
    payload: PurchaseReturnCreate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    """Supplier credit note: reverse the purchase and return goods to the supplier."""
    try:
        ret = create_purchase_return(db, invoice_id, payload, user_id=getattr(_user, "id", None))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    data = PurchaseReturnResponse.model_validate(ret).model_dump(mode="json")
    return ok(data, meta={"id": ret.id})


@router.get("/{invoice_id}/returns")
def list_purchase_returns(invoice_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    returns = (
        db.query(PurchaseReturn)
        .filter(PurchaseReturn.purchase_invoice_id == invoice_id)
        .order_by(PurchaseReturn.id)
        .all()
    )
    return ok([PurchaseReturnResponse.model_validate(r).model_dump(mode="json") for r in returns])
