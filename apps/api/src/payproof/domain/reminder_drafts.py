"""Pure overdue payment reminder draft builder; stdlib only, no I/O."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

DRAFT_STATUS = "DRAFT"
CENT = Decimal("0.01")
ZERO = Decimal("0.00")


@dataclass(frozen=True)
class ReminderDraft:
    receivable_id: Any
    status: str
    subject: str
    body: str


def _require_positive_decimal(value: Decimal) -> Decimal:
    if not isinstance(value, Decimal):
        raise TypeError("Money amount must be Decimal, never float")
    if not value.is_finite():
        raise ValueError("Money amount must be finite")
    amount = value.quantize(CENT, rounding=ROUND_HALF_UP)
    if amount <= ZERO:
        raise ValueError("Balance must be positive")
    return amount


def _require_date(value: date, field_name: str) -> date:
    if isinstance(value, datetime) or not isinstance(value, date):
        raise TypeError(f"{field_name} must be a date")
    return value


def _require_non_empty_str(value: str, field_name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{field_name} must be a str")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be empty")
    return cleaned


def build_reminder_draft(
    receivable_id: Any,
    customer_name: str,
    currency: str,
    balance: Decimal,
    due_date: date,
    today: date,
) -> ReminderDraft:
    """Build an Azerbaijani overdue payment reminder draft without sending it."""
    if receivable_id is None or not str(receivable_id).strip():
        raise ValueError("receivable_id must not be empty")
    name = _require_non_empty_str(customer_name, "customer_name")
    curr = _require_non_empty_str(currency, "currency")
    amount = _require_positive_decimal(balance)
    due = _require_date(due_date, "due_date")
    current_day = _require_date(today, "today")
    if due > current_day:
        raise ValueError("due_date must not be after today")

    amount_text = f"{amount:.2f} {curr}"
    subject = f"Gecikmiş ödəniş xatırlatması: {amount_text}"
    body = (
        f"Hörmətli {name},\n\n"
        f"Son ödəniş tarixi {due.isoformat()} olan {amount_text} məbləğində "
        "ödənişinizin vaxtı keçib. Zəhmət olmasa gecikmiş ödənişi ən qısa zamanda "
        "həyata keçirin."
    )
    return ReminderDraft(
        receivable_id=receivable_id,
        status=DRAFT_STATUS,
        subject=subject,
        body=body,
    )
