from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.journal import JournalEntry, JournalLine
from app.models.user import AuditLog
from app.services.periods import ensure_period_open

Q = Decimal("0.01")


def _d(v: Any) -> Decimal:
    return Decimal(str(v or 0))


def _round(v: Decimal) -> Decimal:
    return v.quantize(Q, rounding=ROUND_HALF_UP)


def create_manual_journal_entry(
    db: Session, payload: dict, user_id: int | None = None, reference_type: str = "MANUAL"
) -> JournalEntry:
    ensure_period_open(db, payload["date"])
    lines_data = payload.pop("lines", [])
    total_debit = sum(_d(line.get("debit", 0)) for line in lines_data)
    total_credit = sum(_d(line.get("credit", 0)) for line in lines_data)
    if total_debit != total_credit:
        raise ValueError(f"Debits ({total_debit}) do not equal credits ({total_credit})")

    entry = JournalEntry(date=payload["date"], description=payload.get("description"), reference_type=reference_type, reference_id=None, created_by=user_id)
    db.add(entry)
    db.flush()

    for line in lines_data:
        db.add(JournalLine(entry_id=entry.id, account_id=line["account_id"], debit=_d(line.get("debit", 0)), credit=_d(line.get("credit", 0)), note=line.get("note")))

    db.add(
        AuditLog(
            actor_user_id=user_id,
            action="manual_journal_entry_created",
            details=f"entry_id={entry.id} total_debit={_round(total_debit)}",
            created_at=datetime.now(UTC),
        )
    )
    db.commit()
    db.refresh(entry)
    return entry


def create_opening_balance(
    db: Session, year: int, date: datetime, lines: list[dict], user_id: int | None = None
) -> JournalEntry:
    """Post the one opening-balance entry for a year.

    The entry is a normal journal entry, so the trial balance, balance sheet
    and every report read it like any other posting. A year keeps exactly one
    opening entry; posting again is a mistake, not an edit.
    """
    existing = (
        db.query(JournalEntry)
        .filter(JournalEntry.reference_type == "OPENING")
        .filter(func.extract("year", JournalEntry.date) == year)
        .first()
    )
    if existing is not None:
        raise ValueError(f"Fiscal year {year} already has an opening balance entry ({existing.id})")

    payload = {"date": date, "description": f"Opening balances {year}", "lines": lines}
    return create_manual_journal_entry(db, payload, user_id=user_id, reference_type="OPENING")


def create_reversal_entry(db: Session, entry_id: int, user_id: int | None = None, reason: str | None = None) -> JournalEntry:
    """Create a reversing journal entry for a posted entry.

    Posted entries are immutable: corrections are made by reversing entries
    with debits and credits swapped, linked back to the original entry.
    """
    original = db.get(JournalEntry, entry_id)
    if original is None:
        raise ValueError(f"Journal entry {entry_id} not found")
    ensure_period_open(db, original.date)

    existing = (
        db.query(JournalEntry)
        .filter(JournalEntry.reference_type == "REVERSAL", JournalEntry.reference_id == entry_id)
        .first()
    )
    if existing is not None:
        raise ValueError(f"Journal entry {entry_id} has already been reversed by entry {existing.id}")

    lines = db.query(JournalLine).filter(JournalLine.entry_id == entry_id).all()
    if not lines:
        raise ValueError(f"Journal entry {entry_id} has no lines")

    reversal = JournalEntry(
        date=original.date,
        description=f"Reversal of entry {entry_id}" + (f": {reason}" if reason else ""),
        reference_type="REVERSAL",
        reference_id=entry_id,
        created_by=user_id,
    )
    db.add(reversal)
    db.flush()
    for line in lines:
        db.add(
            JournalLine(
                entry_id=reversal.id,
                account_id=line.account_id,
                debit=line.credit,
                credit=line.debit,
                note=reason or line.note,
            )
        )
    db.add(
        AuditLog(
            actor_user_id=user_id,
            action="journal_entry_reversed",
            details=f"reversal_entry_id={reversal.id} original_entry_id={entry_id}",
            created_at=datetime.now(UTC),
        )
    )
    db.commit()
    db.refresh(reversal)
    return reversal


def get_trial_balance(db: Session, as_of_date: datetime | None = None) -> list[dict]:
    query = db.query(
        Account.id,
        Account.code,
        Account.name,
        func.coalesce(func.sum(JournalLine.debit), 0).label("total_debit"),
        func.coalesce(func.sum(JournalLine.credit), 0).label("total_credit"),
    ).join(JournalLine, JournalLine.account_id == Account.id).join(JournalEntry, JournalEntry.id == JournalLine.entry_id)

    if as_of_date:
        query = query.filter(JournalEntry.date <= as_of_date)
    else:
        query = query.filter(JournalEntry.date <= datetime.now(UTC))

    query = query.filter(Account.is_active.is_(True)).group_by(Account.id, Account.code, Account.name).order_by(Account.code)
    results = []
    for row in query.all():
        balance = float(row.total_debit) - float(row.total_credit)
        results.append({
            "account_id": row.id,
            "code": row.code,
            "name": row.name,
            "debit": float(row.total_debit),
            "credit": float(row.total_credit),
            "balance": balance,
        })
    return results


def get_profit_loss(db: Session, from_date: datetime, to_date: datetime) -> dict:
    # Net both sides: revenue is credits minus debits (so sale returns and
    # discounts reduce revenue) and expenses are debits minus credits (so
    # contra-expense entries such as purchase discounts reduce expenses).
    revenue_query = db.query(func.coalesce(func.sum(JournalLine.credit - JournalLine.debit), 0)).join(JournalEntry, JournalEntry.id == JournalLine.entry_id).join(Account, Account.id == JournalLine.account_id).filter(Account.account_type == "REVENUE").filter(JournalEntry.date >= from_date).filter(JournalEntry.date <= to_date)
    total_revenue = float(revenue_query.scalar() or 0)

    expense_query = db.query(func.coalesce(func.sum(JournalLine.debit - JournalLine.credit), 0)).join(JournalEntry, JournalEntry.id == JournalLine.entry_id).join(Account, Account.id == JournalLine.account_id).filter(Account.account_type == "EXPENSE").filter(JournalEntry.date >= from_date).filter(JournalEntry.date <= to_date)
    total_expenses = float(expense_query.scalar() or 0)

    net_profit = total_revenue - total_expenses
    return {"total_revenue": total_revenue, "total_expenses": total_expenses, "net_profit": net_profit, "from_date": from_date.isoformat(), "to_date": to_date.isoformat()}


def get_balance_sheet(db: Session, as_of_date: datetime | None = None) -> dict:
    base_filter = JournalEntry.date <= (as_of_date or datetime.now(UTC))

    asset_query = (db.query(func.coalesce(func.sum(JournalLine.debit - JournalLine.credit), 0))
                   .join(Account, Account.id == JournalLine.account_id)
                   .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
                   .filter(Account.account_type == "ASSET")
                   .filter(base_filter))
    total_assets = float(asset_query.scalar() or 0)

    liability_query = (db.query(func.coalesce(func.sum(JournalLine.credit - JournalLine.debit), 0))
                       .join(Account, Account.id == JournalLine.account_id)
                       .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
                       .filter(Account.account_type == "LIABILITY")
                       .filter(base_filter))
    total_liabilities = float(liability_query.scalar() or 0)

    equity_query = (db.query(func.coalesce(func.sum(JournalLine.credit - JournalLine.debit), 0))
                    .join(Account, Account.id == JournalLine.account_id)
                    .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
                    .filter(Account.account_type == "EQUITY")
                    .filter(base_filter))
    total_equity = float(equity_query.scalar() or 0)
    # No closing entry posts profit to retained earnings yet, so include it
    # here or the sheet stops balancing after the first trade.
    net_profit = get_profit_loss(db, datetime(1970, 1, 1, tzinfo=UTC), as_of_date or datetime.now(UTC))["net_profit"]
    total_equity += net_profit

    return {
        "total_assets": total_assets,
        "total_liabilities": total_liabilities,
        "total_equity": total_equity,
        "liabilities_plus_equity": total_liabilities + total_equity,
        "net_profit": net_profit,
        "is_balanced": abs(total_assets - (total_liabilities + total_equity)) < 0.01,
        "as_of_date": (as_of_date or datetime.now(UTC)).isoformat(),
    }


def get_journal_entry(db: Session, entry_id: int) -> dict | None:
    """One posted entry with its nested lines and an explicit balance check."""
    entry = db.get(JournalEntry, entry_id)
    if entry is None:
        return None

    rows = (
        db.query(JournalLine, Account)
        .outerjoin(Account, Account.id == JournalLine.account_id)
        .filter(JournalLine.entry_id == entry_id)
        .order_by(JournalLine.id)
        .all()
    )
    lines = [
        {
            "id": line.id,
            "account_id": line.account_id,
            "account_code": account.code if account else None,
            "account_name": account.name if account else None,
            "debit": float(_d(line.debit)),
            "credit": float(_d(line.credit)),
            "note": line.note,
        }
        for line, account in rows
    ]
    total_debit = sum((_d(line.debit) for line, _ in rows), Decimal("0"))
    total_credit = sum((_d(line.credit) for line, _ in rows), Decimal("0"))

    return {
        "id": entry.id,
        "date": entry.date.isoformat() if entry.date else None,
        "description": entry.description,
        "reference_type": entry.reference_type,
        "reference_id": entry.reference_id,
        "created_by": entry.created_by,
        "total_debit": float(_round(total_debit)),
        "total_credit": float(_round(total_credit)),
        "is_balanced": _round(total_debit) == _round(total_credit),
        "lines": lines,
    }


def _ledger_query(
    db: Session,
    account_id: int | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    reference_type: str | None = None,
    reference_id: int | None = None,
):
    query = db.query(JournalLine, JournalEntry, Account).join(JournalEntry, JournalEntry.id == JournalLine.entry_id).join(Account, Account.id == JournalLine.account_id)
    if account_id is not None:
        query = query.filter(JournalLine.account_id == account_id)
    if reference_type is not None:
        query = query.filter(JournalEntry.reference_type == reference_type)
    if reference_id is not None:
        query = query.filter(JournalEntry.reference_id == reference_id)
    if from_date:
        query = query.filter(JournalEntry.date >= from_date)
    if to_date:
        query = query.filter(JournalEntry.date <= to_date)
    return query


def _ledger_rows(query) -> list[dict]:
    results = []
    for line, entry, account in query.all():
        results.append({
            "entry_id": entry.id,
            "date": entry.date.isoformat() if entry.date else None,
            "description": entry.description,
            "reference_type": entry.reference_type,
            "reference_id": entry.reference_id,
            "account_id": account.id,
            "account_code": account.code,
            "account_name": account.name,
            "debit": float(line.debit),
            "credit": float(line.credit),
            "note": line.note,
        })
    return results


def get_general_ledger(db: Session, account_id: int | None = None, from_date: datetime | None = None, to_date: datetime | None = None, reference_type: str | None = None, reference_id: int | None = None) -> list[dict]:
    query = _ledger_query(db, account_id, from_date, to_date, reference_type, reference_id)
    return _ledger_rows(query.order_by(JournalEntry.date, JournalEntry.id))


def get_general_ledger_page(
    db: Session,
    *,
    page: int,
    page_size: int,
    account_id: int | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    reference_type: str | None = None,
    reference_id: int | None = None,
) -> tuple[list[dict], int]:
    query = _ledger_query(db, account_id, from_date, to_date, reference_type, reference_id)
    total = query.count()
    rows = query.order_by(JournalEntry.date, JournalEntry.id).offset((page - 1) * page_size).limit(page_size)
    return _ledger_rows(rows), total
