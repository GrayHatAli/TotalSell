from datetime import datetime

from sqlalchemy.orm import Session

from app.models.period import FiscalYearLock


class PeriodLockedError(ValueError):
    """Raised when a journal entry falls in a closed fiscal year."""


def ensure_period_open(db: Session, when: datetime) -> None:
    locked = db.query(FiscalYearLock).filter(FiscalYearLock.year == when.year).first()
    if locked is not None:
        raise PeriodLockedError(f"Fiscal year {when.year} is locked")


def list_locked_years(db: Session) -> list[FiscalYearLock]:
    return db.query(FiscalYearLock).order_by(FiscalYearLock.year.desc()).all()


def lock_year(db: Session, year: int, user_id: int | None = None) -> FiscalYearLock:
    existing = db.query(FiscalYearLock).filter(FiscalYearLock.year == year).first()
    if existing is not None:
        return existing
    lock = FiscalYearLock(year=year, locked_by=user_id)
    db.add(lock)
    db.commit()
    db.refresh(lock)
    return lock


def unlock_year(db: Session, year: int) -> bool:
    deleted = db.query(FiscalYearLock).filter(FiscalYearLock.year == year).delete()
    db.commit()
    return deleted > 0
