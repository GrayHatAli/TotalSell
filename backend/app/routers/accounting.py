from datetime import UTC, datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.accounting import OpeningBalanceCreate
from app.schemas.common import ok
from app.services.accounting import create_manual_journal_entry, create_opening_balance, create_reversal_entry, get_balance_sheet, get_general_ledger, get_journal_entry, get_profit_loss, get_trial_balance
from app.services.auth import get_current_admin, get_current_user
from app.services.periods import list_locked_years, lock_year, unlock_year

router = APIRouter(prefix="/accounting", tags=["accounting"])


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    value = value.replace("Z", "+00:00")
    if len(value) > 10:
        return datetime.fromisoformat(value)
    return datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC)


@router.post("/journal-entries")
def create_journal_entry(payload: dict, db: Session = Depends(get_db), _user = Depends(get_current_admin)):
    payload["date"] = _parse_dt(payload.get("date")) or datetime.now(UTC)
    try:
        entry = create_manual_journal_entry(db, payload, user_id=getattr(_user, "id", None))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ok({"id": entry.id, "date": entry.date.isoformat(), "description": entry.description})


@router.post("/journal-entries/{entry_id}/reversal")
def reverse_journal_entry(entry_id: int, db: Session = Depends(get_db), _user = Depends(get_current_admin)):
    """Correct a posted entry by creating a linked reversing entry (immutable history)."""
    try:
        entry = create_reversal_entry(db, entry_id, user_id=getattr(_user, "id", None))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ok({"id": entry.id, "reverses_entry_id": entry.reference_id, "description": entry.description})


@router.get("/journal-entries")
def list_journal_entries(db: Session = Depends(get_db), _user=Depends(get_current_user), account_id: int | None = None, from_date: str | None = None, to_date: str | None = None, reference_type: str | None = None, reference_id: int | None = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200)):
    ledger = get_general_ledger(db, account_id=account_id, from_date=_parse_dt(from_date), to_date=_parse_dt(to_date), reference_type=reference_type, reference_id=reference_id)
    total = len(ledger)
    start = (page - 1) * page_size
    return ok(ledger[start:start + page_size], meta={"page": page, "page_size": page_size, "total": total})


@router.get("/journal-entries/{entry_id}")
def journal_entry_detail(entry_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    data = get_journal_entry(db, entry_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Journal entry not found")
    return ok(data)


@router.get("/general-ledger")
def general_ledger(db: Session = Depends(get_db), _user = Depends(get_current_user), account_id: int | None = None, from_date: str | None = None, to_date: str | None = None):
    ledger = get_general_ledger(db, account_id=account_id, from_date=_parse_dt(from_date), to_date=_parse_dt(to_date))
    return ok(ledger)


@router.post("/opening-balances")
def opening_balances(payload: OpeningBalanceCreate, db: Session = Depends(get_db), _user=Depends(get_current_admin)):
    date = payload.date or datetime(payload.year, 1, 1, tzinfo=UTC)
    if date.year != payload.year:
        raise HTTPException(status_code=400, detail="date must fall in the requested year")
    try:
        entry = create_opening_balance(
            db,
            payload.year,
            date,
            [line.model_dump() for line in payload.lines],
            user_id=getattr(_user, "id", None),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ok({"id": entry.id, "date": entry.date.isoformat(), "description": entry.description})


@router.get("/fiscal-years")
def fiscal_years(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return ok([
        {
            "year": lock.year,
            "locked_by": lock.locked_by,
            "locked_at": lock.created_at.isoformat() if lock.created_at else None,
        }
        for lock in list_locked_years(db)
    ])


@router.post("/fiscal-years/{year}/lock")
def lock_fiscal_year(year: int, db: Session = Depends(get_db), _user=Depends(get_current_admin)):
    lock = lock_year(db, year, user_id=getattr(_user, "id", None))
    return ok({"year": lock.year, "locked": True})


@router.delete("/fiscal-years/{year}/lock")
def unlock_fiscal_year(year: int, db: Session = Depends(get_db), _user=Depends(get_current_admin)):
    return ok({"year": year, "locked": False, "unlocked": unlock_year(db, year)})


@router.get("/trial-balance")
def trial_balance(db: Session = Depends(get_db), _user = Depends(get_current_user), date: str | None = None):
    as_of = _parse_dt(date)
    data = get_trial_balance(db, as_of)
    return ok(data)


@router.get("/profit-loss")
def profit_loss(db: Session = Depends(get_db), _user = Depends(get_current_user), from_date: str | None = None, to_date: str | None = None):
    if not from_date or not to_date:
        raise HTTPException(status_code=400, detail="from_date and to_date are required")
    f = _parse_dt(from_date)
    t = _parse_dt(to_date)
    if f is None or t is None:
        raise HTTPException(status_code=400, detail="Invalid date format")
    data = get_profit_loss(db, f, t)
    return ok(data)


@router.get("/balance-sheet")
def balance_sheet(db: Session = Depends(get_db), _user = Depends(get_current_user), date: str | None = None):
    as_of = _parse_dt(date)
    data = get_balance_sheet(db, as_of)
    return ok(data)
