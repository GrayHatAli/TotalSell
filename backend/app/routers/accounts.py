from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.account import Account
from app.models.user import User
from app.schemas.account import AccountCreate, AccountResponse, AccountUpdate
from app.schemas.common import ok
from app.services.auth import audit_event, get_current_admin, get_current_user

router = APIRouter(prefix="/accounts", tags=["accounts"])

# Codes the invoice and payment services look up by number. Renaming a system
# account is safe; changing its code, type, place in the tree or active flag
# would break posting or reporting.
SYSTEM_ACCOUNT_CODES = frozenset(
    {
        "1110", "1120", "1130", "1140", "1150",
        "2110", "2120",
        "3100", "3200",
        "4100",
        "5100", "5200", "5230", "5300",
    }
)


def _check_parent(db: Session, parent_id: int | None, account_type: str) -> None:
    if parent_id is None:
        return
    parent = db.get(Account, parent_id)
    if parent is None or not parent.is_active:
        raise HTTPException(status_code=400, detail="Parent account is missing or inactive")
    if parent.parent_id is not None:
        raise HTTPException(status_code=400, detail="Accounts can nest two levels only")
    if parent.account_type != account_type:
        raise HTTPException(status_code=400, detail="Parent account has a different type")


def _payload(account: Account) -> dict:
    return AccountResponse.model_validate(account).model_dump(mode="json")


@router.get("")
def list_accounts(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    query = db.query(Account).filter(Account.is_active.is_(True))
    total = query.count()
    accounts = query.order_by(Account.code).offset((page - 1) * page_size).limit(page_size).all()
    return ok([_payload(a) for a in accounts], meta={"page": page, "page_size": page_size, "total": total})


@router.post("", status_code=201)
def create_account(
    payload: AccountCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    if db.query(Account).filter(Account.code == payload.code).first() is not None:
        raise HTTPException(status_code=409, detail="An account with this code already exists")
    _check_parent(db, payload.parent_id, payload.account_type)

    account = Account(
        code=payload.code,
        name=payload.name,
        account_type=payload.account_type,
        parent_id=payload.parent_id,
        is_active=True,
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    audit_event(
        db,
        "account_created",
        actor_user_id=admin.id,
        details=f"account_id={account.id} code={account.code} parent_id={account.parent_id}",
    )
    return ok(_payload(account))


@router.patch("/{account_id}")
def update_account(
    account_id: int,
    payload: AccountUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    if account.code in SYSTEM_ACCOUNT_CODES:
        if payload.parent_id is not None or payload.is_active is False:
            raise HTTPException(
                status_code=400,
                detail="This account is used by posting and cannot be moved or deactivated",
            )

    if payload.parent_id is not None:
        if payload.parent_id == account.id:
            raise HTTPException(status_code=400, detail="An account cannot be its own parent")
        _check_parent(db, payload.parent_id, account.account_type)
        if db.query(Account).filter(Account.parent_id == account.id).first() is not None:
            raise HTTPException(status_code=400, detail="An account with children cannot become a child")
        account.parent_id = payload.parent_id
    if payload.name is not None:
        account.name = payload.name
    if payload.is_active is not None:
        account.is_active = payload.is_active

    db.commit()
    db.refresh(account)
    audit_event(
        db,
        "account_updated",
        actor_user_id=admin.id,
        details=f"account_id={account.id} fields={','.join(payload.model_dump(exclude_none=True))}",
    )
    return ok(_payload(account))
