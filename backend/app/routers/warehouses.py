from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.inventory import StockTransfer, Warehouse
from app.schemas.common import ok
from app.schemas.inventory import WarehouseCreate, WarehouseResponse, WarehouseUpdate
from app.services.auth import audit_event, get_current_user

router = APIRouter(prefix="/warehouses", tags=["warehouses"])


@router.get("")
def list_warehouses(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    search: str | None = None,
    include_inactive: bool = Query(False),
):
    query = db.query(Warehouse).filter(Warehouse.deleted_at.is_(None))
    if not include_inactive:
        query = query.filter(Warehouse.active.is_(True))
    if search:
        like = f"%{search}%"
        query = query.filter(or_(Warehouse.name.ilike(like), Warehouse.code.ilike(like)))
    items = query.order_by(Warehouse.id).all()
    return ok([WarehouseResponse.model_validate(w).model_dump(mode="json") for w in items])


@router.post("")
def create_warehouse(payload: WarehouseCreate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Warehouse name is required")
    duplicate = (
        db.query(Warehouse)
        .filter(Warehouse.name == name, Warehouse.deleted_at.is_(None))
        .first()
    )
    if duplicate is not None:
        raise HTTPException(status_code=400, detail="Warehouse name already exists")
    warehouse = Warehouse(
        name=name,
        code=(payload.code or "").strip() or None,
        address=(payload.address or "").strip() or None,
        note=(payload.note or "").strip() or None,
        active=payload.active,
    )
    db.add(warehouse)
    db.commit()
    db.refresh(warehouse)
    audit_event(db, "warehouse_created", actor_user_id=getattr(user, "id", None), details=f"warehouse_id={warehouse.id} name={warehouse.name}")
    return ok(WarehouseResponse.model_validate(warehouse).model_dump(mode="json"), meta={"id": warehouse.id})


@router.patch("/{warehouse_id}")
def update_warehouse(
    warehouse_id: int,
    payload: WarehouseUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    warehouse = db.get(Warehouse, warehouse_id)
    if warehouse is None or warehouse.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Warehouse not found")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        name = data["name"].strip()
        if not name:
            raise HTTPException(status_code=422, detail="Warehouse name is required")
        duplicate = (
            db.query(Warehouse)
            .filter(Warehouse.name == name, Warehouse.id != warehouse_id, Warehouse.deleted_at.is_(None))
            .first()
        )
        if duplicate is not None:
            raise HTTPException(status_code=400, detail="Warehouse name already exists")
        data["name"] = name
    for key in ("code", "address", "note"):
        if key in data and isinstance(data[key], str):
            data[key] = data[key].strip() or None
    for key, value in data.items():
        setattr(warehouse, key, value)
    db.commit()
    db.refresh(warehouse)
    audit_event(db, "warehouse_updated", actor_user_id=getattr(user, "id", None), details=f"warehouse_id={warehouse_id}")
    return ok(WarehouseResponse.model_validate(warehouse).model_dump(mode="json"))


@router.delete("/{warehouse_id}")
def delete_warehouse(warehouse_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    warehouse = db.get(Warehouse, warehouse_id)
    if warehouse is None or warehouse.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Warehouse not found")
    used = db.query(StockTransfer.id).filter(StockTransfer.warehouse_id == warehouse_id).first()
    if used is not None:
        raise HTTPException(status_code=422, detail="Warehouse has transfers and cannot be deleted")
    warehouse.deleted_at = datetime.now(UTC)
    db.commit()
    audit_event(db, "warehouse_deleted", actor_user_id=getattr(user, "id", None), details=f"warehouse_id={warehouse_id} name={warehouse.name}")
    return ok({"status": "deleted"})
