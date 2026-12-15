from datetime import UTC, datetime, timedelta


def parse_date(value: str | None, *, end_of_day: bool = False) -> datetime | None:
    """Parse an API date or timestamp, or return None when it is invalid.

    A bare YYYY-MM-DD is a calendar day. As an upper bound it must cover the
    whole day, not stop at midnight.
    """
    if not value:
        return None
    value = value.replace("Z", "+00:00")
    try:
        if len(value) > 10:
            return datetime.fromisoformat(value)
        day = datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC)
    except ValueError:
        return None
    return day + timedelta(days=1) - timedelta(microseconds=1) if end_of_day else day
