from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.period import FiscalYear
from app.models.user import AuditLog
from app.services.jalali import jalali_to_gregorian, to_jalali_parts


class PeriodLockedError(ValueError):
    """Raised when a document date is locked or is not inside any fiscal year."""


def fiscal_year_for_date(db: Session, day: date) -> FiscalYear | None:
    return (
        db.query(FiscalYear)
        .filter(FiscalYear.start_date <= day, FiscalYear.end_date >= day)
        .first()
    )


def ensure_period_open(db: Session, when: datetime) -> None:
    day = when.date() if isinstance(when, datetime) else when
    fiscal_year = fiscal_year_for_date(db, day)
    if fiscal_year is None:
        raise PeriodLockedError(f"No fiscal year covers {day.isoformat()}")
    if fiscal_year.lock_date is not None:
        raise PeriodLockedError(f"Fiscal year {fiscal_year.title} is locked")


def list_fiscal_years(db: Session) -> list[FiscalYear]:
    return db.query(FiscalYear).order_by(FiscalYear.start_date).all()


def default_fiscal_year_end(start: date) -> date:
    """29 Esfand of the start's Jalali year; after 29 Esfand (leap 30) use next year."""
    jy = to_jalali_parts(start)[0]
    end = jalali_to_gregorian(jy, 12, 29)
    if end < start:
        end = jalali_to_gregorian(jy + 1, 12, 29)
    return end


def create_fiscal_year(
    db: Session,
    title: str,
    start_date: date | None = None,
    end_date: date | None = None,
    user_id: int | None = None,
) -> FiscalYear:
    title = title.strip()
    if not title:
        raise ValueError("Title is required")

    existing = db.query(FiscalYear).order_by(FiscalYear.end_date.desc()).all()
    if existing:
        expected_start = existing[0].end_date + timedelta(days=1)
        if start_date is None:
            start_date = expected_start
        if start_date != expected_start:
            raise ValueError(
                "Start date must be one day after the previous fiscal year end "
                f"({expected_start.isoformat()})"
            )
    elif start_date is None:
        start_date = date.today()

    if end_date is None:
        end_date = default_fiscal_year_end(start_date)
    if end_date < start_date:
        raise ValueError("End date must be on or after start date")
    if (end_date - start_date).days + 1 > 366:
        raise ValueError("Fiscal year cannot be longer than 366 days")

    overlap = next(
        (fy for fy in existing if fy.start_date <= end_date and fy.end_date >= start_date),
        None,
    )
    if overlap is not None:
        raise ValueError(f"Fiscal year overlaps {overlap.title}")

    fiscal_year = FiscalYear(title=title, start_date=start_date, end_date=end_date)
    db.add(fiscal_year)
    db.add(
        AuditLog(
            actor_user_id=user_id,
            action="fiscal_year_created",
            details=f"title={title} {start_date.isoformat()}..{end_date.isoformat()}",
            created_at=datetime.now(UTC),
        )
    )
    db.commit()
    db.refresh(fiscal_year)
    return fiscal_year
