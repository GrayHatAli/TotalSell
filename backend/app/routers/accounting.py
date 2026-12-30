from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.period import FiscalYear
from app.schemas.accounting import FiscalYearCreate, OpeningBalanceCreate
from app.schemas.common import ok
from app.services.accounting import close_fiscal_year as close_fiscal_year_service
from app.services.accounting import create_manual_journal_entry, create_opening_balance, create_reversal_entry, get_balance_sheet, get_general_ledger, get_general_ledger_page, get_journal_entry, get_profit_loss, get_trial_balance
from app.services.auth import get_current_admin, get_current_user
from app.services.date_parse import parse_date_or_400
from app.services.periods import create_fiscal_year, fiscal_year_for_date, list_fiscal_years

router = APIRouter(prefix="/accounting", tags=["accounting"])


def _fiscal_year_payload(fiscal_year: FiscalYear) -> dict:
    return {
        "id": fiscal_year.id,
        "title": fiscal_year.title,
        "start_date": fiscal_year.start_date.isoformat(),
        "end_date": fiscal_year.end_date.isoformat(),
        "lock_date": fiscal_year.lock_date.isoformat() if fiscal_year.lock_date else None,
        "locked_by": fiscal_year.locked_by,
    }


@router.post("/journal-entries")
def create_journal_entry(payload: dict, db: Session = Depends(get_db), _user = Depends(get_current_admin)):
    payload["date"] = parse_date_or_400(payload.get("date")) or datetime.now(UTC)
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
    ledger, total = get_general_ledger_page(
        db,
        page=page,
        page_size=page_size,
        account_id=account_id,
        from_date=parse_date_or_400(from_date),
        to_date=parse_date_or_400(to_date, end_of_day=True),
        reference_type=reference_type,
        reference_id=reference_id,
    )
    return ok(ledger, meta={"page": page, "page_size": page_size, "total": total})


@router.get("/journal-entries/{entry_id}")
def journal_entry_detail(entry_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    data = get_journal_entry(db, entry_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Journal entry not found")
    return ok(data)


@router.get("/general-ledger")
def general_ledger(db: Session = Depends(get_db), _user=Depends(get_current_user), account_id: int | None = None, from_date: str | None = None, to_date: str | None = None):
    ledger = get_general_ledger(db, account_id=account_id, from_date=parse_date_or_400(from_date), to_date=parse_date_or_400(to_date, end_of_day=True))
    return ok(ledger)


@router.post("/opening-balances")
def opening_balances(payload: OpeningBalanceCreate, db: Session = Depends(get_db), _user=Depends(get_current_admin)):
    fiscal_year: FiscalYear | None = None
    when: datetime
    if payload.fiscal_year_id is not None:
        fiscal_year = db.get(FiscalYear, payload.fiscal_year_id)
        if fiscal_year is None:
            raise HTTPException(status_code=400, detail="Fiscal year not found")
        when = payload.date or datetime(
            fiscal_year.start_date.year,
            fiscal_year.start_date.month,
            fiscal_year.start_date.day,
            tzinfo=UTC,
        )
        if not (fiscal_year.start_date <= when.date() <= fiscal_year.end_date):
            raise HTTPException(status_code=400, detail="date must fall in the selected fiscal year")
    else:
        if payload.year is not None and payload.date is not None and payload.date.year != payload.year:
            raise HTTPException(status_code=400, detail="date must fall in the requested year")
        if payload.date is not None:
            when = payload.date
        elif payload.year is not None:
            candidate = fiscal_year_for_date(db, datetime(payload.year, 1, 1).date())
            if candidate is not None and candidate.start_date.year == payload.year:
                when = datetime(candidate.start_date.year, candidate.start_date.month, candidate.start_date.day, tzinfo=UTC)
            else:
                when = datetime(payload.year, 1, 1, tzinfo=UTC)
        else:
            raise HTTPException(status_code=400, detail="fiscal_year_id, year or date is required")
        fiscal_year = fiscal_year_for_date(db, when.date())
    if fiscal_year is None:
        raise HTTPException(status_code=400, detail="No fiscal year covers this date")
    try:
        entry = create_opening_balance(
            db,
            fiscal_year,
            when,
            [line.model_dump() for line in payload.lines],
            user_id=getattr(_user, "id", None),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ok({"id": entry.id, "date": entry.date.isoformat(), "description": entry.description})


@router.get("/fiscal-years")
def fiscal_years(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return ok([_fiscal_year_payload(fiscal_year) for fiscal_year in list_fiscal_years(db)])


@router.post("/fiscal-years")
def create_fiscal_year_route(payload: FiscalYearCreate, db: Session = Depends(get_db), _user=Depends(get_current_admin)):
    try:
        fiscal_year = create_fiscal_year(
            db,
            payload.title,
            payload.start_date,
            payload.end_date,
            user_id=getattr(_user, "id", None),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ok(_fiscal_year_payload(fiscal_year))


@router.post("/fiscal-years/{fiscal_year_id}/close")
def close_fiscal_year(fiscal_year_id: int, db: Session = Depends(get_db), _user=Depends(get_current_admin)):
    try:
        fiscal_year, entry = close_fiscal_year_service(
            db, fiscal_year_id, user_id=getattr(_user, "id", None)
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    data = _fiscal_year_payload(fiscal_year)
    data["closing_entry_id"] = entry.id if entry is not None else None
    return ok(data)


@router.get("/trial-balance")
def trial_balance(db: Session = Depends(get_db), _user = Depends(get_current_user), date: str | None = None):
    as_of = parse_date_or_400(date, end_of_day=True)
    data = get_trial_balance(db, as_of)
    return ok(data)


@router.get("/profit-loss")
def profit_loss(db: Session = Depends(get_db), _user = Depends(get_current_user), from_date: str | None = None, to_date: str | None = None):
    if not from_date or not to_date:
        raise HTTPException(status_code=400, detail="from_date and to_date are required")
    f = parse_date_or_400(from_date)
    t = parse_date_or_400(to_date, end_of_day=True)
    if f is None or t is None:
        raise HTTPException(status_code=400, detail="from_date and to_date are required")
    data = get_profit_loss(db, f, t)
    return ok(data)


@router.get("/balance-sheet")
def balance_sheet(db: Session = Depends(get_db), _user = Depends(get_current_user), date: str | None = None):
    as_of = parse_date_or_400(date, end_of_day=True)
    data = get_balance_sheet(db, as_of)
    return ok(data)
