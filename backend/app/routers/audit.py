from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import AuditLog, User
from app.schemas.common import ok
from app.services.auth import get_current_admin

router = APIRouter(prefix="/audit", tags=["audit"])


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    value = value.replace("Z", "+00:00")
    if len(value) > 10:
        return datetime.fromisoformat(value)
    return datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC)


@router.get("/logs")
def list_audit_logs(
    db: Session = Depends(get_db),
    _admin: User = Depends(get_current_admin),
    action: str | None = None,
    actor_user_id: int | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    query = db.query(AuditLog, User.email).outerjoin(User, User.id == AuditLog.actor_user_id)
    if action:
        query = query.filter(AuditLog.action == action)
    if actor_user_id is not None:
        query = query.filter(AuditLog.actor_user_id == actor_user_id)
    from_dt = _parse_dt(from_date)
    if from_dt is not None:
        query = query.filter(AuditLog.created_at >= from_dt)
    to_dt = _parse_dt(to_date)
    if to_dt is not None:
        query = query.filter(AuditLog.created_at <= to_dt)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(AuditLog.action.ilike(term), AuditLog.details.ilike(term)))

    total = query.count()
    rows = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        {
            "id": log.id,
            "action": log.action,
            "actor_user_id": log.actor_user_id,
            "actor_email": email,
            "details": log.details,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log, email in rows
    ]
    return ok(items, meta={"page": page, "page_size": page_size, "total": total})
