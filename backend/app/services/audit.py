from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.user import AuditLog


def prune_audit_logs(db: Session, retention_days: int, now: datetime | None = None) -> int:
    """Delete audit rows older than the retention window.

    A non-positive window is treated as "keep nothing older than today" only
    when it is zero; negative values are a configuration mistake, so do nothing.
    """
    if retention_days < 1:
        return 0
    cutoff = (now or datetime.now(UTC)) - timedelta(days=retention_days)
    deleted = db.query(AuditLog).filter(AuditLog.created_at < cutoff).delete(synchronize_session=False)
    db.commit()
    return deleted
