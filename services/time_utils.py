from datetime import datetime, timezone, timedelta

# Indian Standard Time (IST, UTC+05:30)
IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def now_ist() -> datetime:
    """Returns the current datetime in Indian Standard Time (IST)."""
    return datetime.now(IST)


def now_ist_iso() -> str:
    """Returns the current datetime in IST as an ISO 8601 string."""
    return datetime.now(IST).isoformat()


def to_ist(dt_or_iso) -> datetime:
    """
    Safely converts a datetime object or ISO string to an IST-aware datetime.
    If the datetime is naive, assumes UTC (legacy format) and converts to IST.
    """
    if dt_or_iso is None:
        return None
    if isinstance(dt_or_iso, str):
        iso_clean = dt_or_iso.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso_clean)
    elif isinstance(dt_or_iso, datetime):
        dt = dt_or_iso
    else:
        return None

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST)


def format_ist_time(dt_or_iso) -> str:
    """Formats datetime or ISO string to '%I:%M %p' in IST."""
    if not dt_or_iso:
        return "—"
    try:
        dt = to_ist(dt_or_iso)
        if not dt:
            return "—"
        return dt.strftime("%I:%M %p")
    except Exception:
        return str(dt_or_iso)


def format_ist_datetime(dt_or_iso) -> str:
    """Formats datetime or ISO string to '%b %d, %Y %I:%M %p' in IST."""
    if not dt_or_iso:
        return "—"
    try:
        dt = to_ist(dt_or_iso)
        if not dt:
            return "—"
        return dt.strftime("%b %d, %Y %I:%M %p")
    except Exception:
        return str(dt_or_iso)

