"""Pure payment reminder domain rules; stdlib only, exact Decimal money."""

from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def _require_decimal(value: Decimal) -> Decimal:
    if not isinstance(value, Decimal):
        raise TypeError("Money amount must be Decimal, never float")
    if not value.is_finite():
        raise ValueError("Money amount must be finite")
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _load_timezone(company_timezone: str) -> ZoneInfo:
    if not isinstance(company_timezone, str) or not company_timezone.strip():
        raise ValueError("Company timezone must be a non-empty IANA name")
    try:
        return ZoneInfo(company_timezone)
    except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
        raise ValueError(f"Invalid IANA timezone: {company_timezone!r}") from exc


def _resolve_today(today: date | datetime, tz: ZoneInfo) -> date:
    if isinstance(today, datetime):
        if today.tzinfo is None or today.utcoffset() is None:
            raise ValueError("Datetime today must be timezone-aware")
        return today.astimezone(tz).date()
    if isinstance(today, date):
        return today
    raise TypeError("today must be a date or timezone-aware datetime")


def plan_reminder_dates(
    due_date: date | None,
    balance: Decimal,
    company_timezone: str,
    today: date | datetime,
    interval_days: int,
) -> list[date]:
    """Return planned overdue reminder dates spaced by interval_days up to local today."""
    bal = _require_decimal(balance)
    tz = _load_timezone(company_timezone)
    local_today = _resolve_today(today, tz)
    if isinstance(interval_days, bool) or not isinstance(interval_days, int):
        raise TypeError("interval_days must be an int")
    if interval_days <= 0:
        raise ValueError("interval_days must be positive")
    if due_date is None:
        return []
    if isinstance(due_date, datetime) or not isinstance(due_date, date):
        raise TypeError("due_date must be a date or None")
    if bal <= ZERO:
        return []

    step = timedelta(days=interval_days)
    planned: list[date] = []
    candidate = due_date + step
    while candidate <= local_today:
        planned.append(candidate)
        candidate += step
    return planned


def reminder_idempotency_key(receivable_id: Any, reminder_date: date) -> str:
    """Build deterministic colon-joined idempotency key for a receivable reminder."""
    if receivable_id is None:
        raise ValueError("receivable_id must not be None")
    rec_id = str(receivable_id).strip()
    if not rec_id:
        raise ValueError("receivable_id must not be empty")
    if isinstance(reminder_date, datetime) or not isinstance(reminder_date, date):
        raise TypeError("reminder_date must be a date")
    return f"{rec_id}:{reminder_date.isoformat()}"
