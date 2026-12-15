from datetime import UTC, datetime, timedelta

from fastapi import HTTPException


def parse_date(value: str | None, *, end_of_day: bool = False) -> datetime | None:
    """Parse an API date or timestamp, or return None when it is invalid.

    A bare YYYY-MM-DD is a calendar day. As an upper bound it must cover the
    whole day, not stop at midnight.
    """
    if not value or not isinstance(value, str):
        return None
    value = value.replace("Z", "+00:00")
    try:
        if len(value) > 10:
            return datetime.fromisoformat(value)
        day = datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC)
    except ValueError:
        return None
    return day + timedelta(days=1) - timedelta(microseconds=1) if end_of_day else day


def parse_date_or_400(value: str | None, *, end_of_day: bool = False) -> datetime | None:
    """Like parse_date, but a non-empty value that cannot be parsed answers 400."""
    if not value:
        return None
    parsed = parse_date(value, end_of_day=end_of_day)
    if parsed is None:
        raise HTTPException(status_code=400, detail="Invalid date format")
    return parsed
