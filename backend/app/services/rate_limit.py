"""Per-user throttle for the expensive downloads (report exports and invoice PDFs).

In-process like the login counter: it fits the single-instance self-hosted
deployment, and a multi-instance setup needs shared storage instead.
"""
import time

from fastapi import Depends, HTTPException, status

from app.config import get_settings
from app.models.user import User
from app.services.auth import get_current_user

_hits: dict[str, list[float]] = {}


def too_many_hits(key: str, limit: int, window_seconds: int = 60) -> bool:
    """Count one hit and say whether the key is now over its limit."""
    now = time.monotonic()
    hits = [t for t in _hits.get(key, []) if now - t < window_seconds]
    over = len(hits) >= limit
    if not over:
        hits.append(now)
    _hits[key] = hits
    return over


def export_rate_limit(user: User = Depends(get_current_user)) -> User:
    if too_many_hits(f"export:{user.id}", get_settings().export_max_per_minute):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many downloads, try again in a minute",
        )
    return user
