from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.supplier import Supplier
from app.models.supplier_bank_account import SupplierBankAccount
from app.schemas.common import ok
from app.schemas.supplier_bank_account import (
    SupplierBankAccountCreate,
    SupplierBankAccountResponse,
    SupplierBankAccountUpdate,
)
from app.services.auth import audit_event, get_current_user

router = APIRouter(prefix="/supplier-bank-accounts", tags=["supplier-bank-accounts"])


def _payload(account: SupplierBankAccount) -> dict:
    data = SupplierBankAccountResponse.model_validate(account).model_dump(mode="json")
    data["supplier_name"] = account.supplier.name if account.supplier else None
    return data


@router.get("")
def list_supplier_bank_accounts(
    supplier_id: int | None = None,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    query = (
        db.query(SupplierBankAccount)
        .options(joinedload(SupplierBankAccount.supplier))
        .filter(SupplierBankAccount.deleted_at.is_(None))
    )
    if supplier_id is not None:
        query = query.filter(SupplierBankAccount.supplier_id == supplier_id)
    items = query.order_by(SupplierBankAccount.id).all()
    return ok([_payload(i) for i in items])


@router.post("")
def create_supplier_bank_account(
    payload: SupplierBankAccountCreate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    supplier = db.get(Supplier, payload.supplier_id)
    if supplier is None or supplier.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Supplier not found")
    account = SupplierBankAccount(**payload.model_dump())
    db.add(account)
    db.commit()
    db.refresh(account)
    audit_event(
        db,
        "supplier_bank_account_created",
        actor_user_id=getattr(_user, "id", None),
        details=f"supplier_bank_account_id={account.id} supplier_id={account.supplier_id}",
    )
    return ok(_payload(account), meta={"id": account.id})


@router.patch("/{account_id}")
def update_supplier_bank_account(
    account_id: int,
    payload: SupplierBankAccountUpdate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    account = db.get(SupplierBankAccount, account_id)
    if account is None or account.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Supplier bank account not found")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data:
        if data["name"] is None or not data["name"].strip():
            raise HTTPException(status_code=422, detail="Account name is required")
        data["name"] = data["name"].strip()
    if "active" in data and data["active"] is None:
        raise HTTPException(status_code=422, detail="active cannot be null")
    for key, value in data.items():
        setattr(account, key, value)
    db.commit()
    db.refresh(account)
    audit_event(
        db,
        "supplier_bank_account_updated",
        actor_user_id=getattr(_user, "id", None),
        details=f"supplier_bank_account_id={account_id} fields={','.join(sorted(data))}",
    )
    return ok(_payload(account))


@router.delete("/{account_id}")
def delete_supplier_bank_account(
    account_id: int,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    account = db.get(SupplierBankAccount, account_id)
    if account is None or account.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Supplier bank account not found")
    account.deleted_at = datetime.now(UTC)
    db.add(account)
    db.commit()
    audit_event(
        db,
        "supplier_bank_account_deleted",
        actor_user_id=getattr(_user, "id", None),
        details=f"supplier_bank_account_id={account_id}",
    )
    return ok({"status": "deleted"})
