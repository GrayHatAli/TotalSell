from datetime import UTC, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.journal import JournalEntry, JournalLine
from app.models.period import FiscalYear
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


def _fiscal_year_bounds(fiscal_year: FiscalYear) -> tuple[datetime, datetime]:
    start = datetime.combine(fiscal_year.start_date, time.min, tzinfo=UTC)
    end = datetime.combine(fiscal_year.end_date + timedelta(days=1), time.min, tzinfo=UTC)
    return start, end


def create_opening_balance(
    db: Session, fiscal_year: FiscalYear, date: datetime, lines: list[dict], user_id: int | None = None
) -> JournalEntry:
    """Post the one opening-balance entry for a fiscal year.

    The entry is a normal journal entry, so the trial balance, balance sheet
    and every report read it like any other posting. A fiscal year keeps
    exactly one opening entry; posting again is a mistake, not an edit.
    """
    start, end = _fiscal_year_bounds(fiscal_year)
    existing = (
        db.query(JournalEntry)
        .filter(JournalEntry.reference_type == "OPENING")
        .filter(JournalEntry.date >= start)
        .filter(JournalEntry.date < end)
        .first()
    )
    if existing is not None:
        raise ValueError(
            f"Fiscal year {fiscal_year.title} already has an opening balance entry ({existing.id})"
        )

    payload = {
        "date": date,
        "description": f"Opening balances {fiscal_year.title}",
        "lines": lines,
    }
    return create_manual_journal_entry(db, payload, user_id=user_id, reference_type="OPENING")


def close_fiscal_year(
    db: Session, fiscal_year_id: int, user_id: int | None = None
) -> tuple[FiscalYear, JournalEntry | None]:
    """Close a fiscal year: zero P&L into retained earnings, then lock the dates."""
    fiscal_year = db.get(FiscalYear, fiscal_year_id)
    if fiscal_year is None:
        raise ValueError("Fiscal year not found")
    if fiscal_year.lock_date is not None:
        raise ValueError(f"Fiscal year {fiscal_year.title} is already closed")

    start, end = _fiscal_year_bounds(fiscal_year)
    rows = (
        db.query(
            Account.id,
            func.coalesce(func.sum(JournalLine.debit - JournalLine.credit), 0),
        )
        .join(JournalLine, JournalLine.account_id == Account.id)
        .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
        .filter(Account.account_type.in_(("REVENUE", "EXPENSE")))
        .filter(JournalEntry.date >= start)
        .filter(JournalEntry.date < end)
        .group_by(Account.id)
        .all()
    )

    lines: list[tuple[int, Decimal, Decimal]] = []
    net_total = Decimal("0")
    for account_id, net_raw in rows:
        net = _d(net_raw)
        if net == 0:
            continue
        net_total += net
        # Closing line is the opposite of the account's debit-minus-credit balance.
        lines.append(
            (account_id, _round(-net) if net < 0 else Decimal("0"), _round(net) if net > 0 else Decimal("0"))
        )

    profit = -net_total
    retained = db.query(Account).filter(Account.code == "3200").first()
    if retained is None:
        raise ValueError("Retained earnings account (3200) is missing")
    if profit > 0:
        lines.append((retained.id, Decimal("0"), _round(profit)))
    elif profit < 0:
        lines.append((retained.id, _round(-profit), Decimal("0")))

    entry: JournalEntry | None = None
    if lines:
        entry = JournalEntry(
            date=datetime.combine(fiscal_year.end_date, time.min, tzinfo=UTC),
            description=f"Closing entry {fiscal_year.title}",
            reference_type="CLOSING",
            reference_id=fiscal_year.id,
            created_by=user_id,
        )
        db.add(entry)
        db.flush()
        for account_id, debit, credit in lines:
            db.add(
                JournalLine(
                    entry_id=entry.id,
                    account_id=account_id,
                    debit=debit,
                    credit=credit,
                )
            )

    fiscal_year.lock_date = datetime.now(UTC)
    fiscal_year.locked_by = user_id
    db.add(
        AuditLog(
            actor_user_id=user_id,
            action="fiscal_year_closed",
            details=f"title={fiscal_year.title} closing_entry_id={entry.id if entry else None}",
            created_at=datetime.now(UTC),
        )
    )
    db.commit()
    db.refresh(fiscal_year)
    if entry is not None:
        db.refresh(entry)
    return fiscal_year, entry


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
    not_closing = (JournalEntry.reference_type.is_(None)) | (JournalEntry.reference_type != "CLOSING")
    revenue_query = db.query(func.coalesce(func.sum(JournalLine.credit - JournalLine.debit), 0)).join(JournalEntry, JournalEntry.id == JournalLine.entry_id).join(Account, Account.id == JournalLine.account_id).filter(Account.account_type == "REVENUE").filter(not_closing).filter(JournalEntry.date >= from_date).filter(JournalEntry.date <= to_date)
    total_revenue = float(revenue_query.scalar() or 0)

    expense_query = db.query(func.coalesce(func.sum(JournalLine.debit - JournalLine.credit), 0)).join(JournalEntry, JournalEntry.id == JournalLine.entry_id).join(Account, Account.id == JournalLine.account_id).filter(Account.account_type == "EXPENSE").filter(not_closing).filter(JournalEntry.date >= from_date).filter(JournalEntry.date <= to_date)
    total_expenses = float(expense_query.scalar() or 0)

    net_profit = total_revenue - total_expenses
    return {"total_revenue": total_revenue, "total_expenses": total_expenses, "net_profit": net_profit, "from_date": from_date.isoformat(), "to_date": to_date.isoformat()}


def get_balance_sheet(db: Session, as_of_date: datetime | None = None) -> dict:
    as_of = as_of_date or datetime.now(UTC)
    # One grouped scan instead of five type filters over the same journal.
    rows = (
        db.query(
            Account.account_type,
            func.coalesce(func.sum(JournalLine.debit - JournalLine.credit), 0),
        )
        .join(JournalLine, JournalLine.account_id == Account.id)
        .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
        .filter(Account.account_type.in_(("ASSET", "LIABILITY", "EQUITY", "REVENUE", "EXPENSE")))
        .filter(JournalEntry.date <= as_of)
        .group_by(Account.account_type)
        .all()
    )
    net = {account_type: float(total or 0) for account_type, total in rows}
    total_assets = net.get("ASSET", 0.0)
    total_liabilities = -net.get("LIABILITY", 0.0)
    total_equity = -net.get("EQUITY", 0.0)
    # No closing entry posts profit to retained earnings yet, so include it
    # here or the sheet stops balancing after the first trade.
    net_profit = -net.get("REVENUE", 0.0) - net.get("EXPENSE", 0.0)
    total_equity += net_profit

    return {
        "total_assets": total_assets,
        "total_liabilities": total_liabilities,
        "total_equity": total_equity,
        "liabilities_plus_equity": total_liabilities + total_equity,
        "net_profit": net_profit,
        "is_balanced": abs(total_assets - (total_liabilities + total_equity)) < 0.01,
        "as_of_date": as_of.isoformat(),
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
