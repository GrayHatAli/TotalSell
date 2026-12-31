from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.inventory import StockTransfer
from app.schemas.common import ok
from app.schemas.inventory import StockTransferCreate, StockTransferUpdate
from app.services.auth import get_current_admin, get_current_user
from app.services.invoice import InvoiceError
from app.services.periods import PeriodLockedError
from app.services.stock_transfer import (
    create_stock_transfer,
    delete_stock_transfer,
    serialize_transfer,
    update_stock_transfer,
)

router = APIRouter(prefix="/stock-transfers", tags=["stock-transfers"])


@router.get("")
def list_stock_transfers(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    transfer_type: str | None = None,
    warehouse_id: int | None = None,
    source_type: str | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    query = db.query(StockTransfer)
    if transfer_type:
        query = query.filter(StockTransfer.transfer_type == transfer_type)
    if warehouse_id is not None:
        query = query.filter(StockTransfer.warehouse_id == warehouse_id)
    if source_type:
        query = query.filter(StockTransfer.source_type == source_type)
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                StockTransfer.number.ilike(like),
                StockTransfer.reference_number.ilike(like),
                StockTransfer.note.ilike(like),
            )
        )
    query = query.order_by(StockTransfer.date.desc(), StockTransfer.id.desc())
    total = query.count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return ok(
        [serialize_transfer(db, row) for row in rows],
        meta={"page": page, "page_size": page_size, "total": total},
    )


@router.get("/{transfer_id}")
def get_stock_transfer(transfer_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    transfer = db.get(StockTransfer, transfer_id)
    if transfer is None:
        raise HTTPException(status_code=404, detail="Stock transfer not found")
    return ok(serialize_transfer(db, transfer))


@router.post("")
def create_stock_transfer_endpoint(
    payload: StockTransferCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_admin),
):
    try:
        transfer = create_stock_transfer(db, payload, user_id=getattr(user, "id", None))
    except (InvoiceError, PeriodLockedError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ok(serialize_transfer(db, transfer), meta={"id": transfer.id})


@router.put("/{transfer_id}")
def update_stock_transfer_endpoint(
    transfer_id: int,
    payload: StockTransferUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_admin),
):
    try:
        transfer = update_stock_transfer(db, transfer_id, payload, user_id=getattr(user, "id", None))
    except (InvoiceError, PeriodLockedError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ok(serialize_transfer(db, transfer), meta={"id": transfer.id})


@router.delete("/{transfer_id}")
def delete_stock_transfer_endpoint(
    transfer_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_admin),
):
    try:
        delete_stock_transfer(db, transfer_id, user_id=getattr(user, "id", None))
    except (InvoiceError, PeriodLockedError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ok({"status": "deleted"})
