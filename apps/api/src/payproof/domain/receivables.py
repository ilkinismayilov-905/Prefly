"""Pure receivable domain rules; stdlib only, exact Decimal money quantized to 0.01."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Any

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


class EntryKind(StrEnum):
    PAYMENT = "PAYMENT"
    REVERSAL = "REVERSAL"


class PaidState(StrEnum):
    UNPAID = "UNPAID"
    PARTIAL = "PARTIAL"
    PAID = "PAID"


class ReceivableRuleError(Exception):
    def __init__(self, code: str, message: str | None = None) -> None:
        self.code = code
        super().__init__(message or code)


def _require_decimal(value: Decimal) -> Decimal:
    if not isinstance(value, Decimal):
        raise TypeError("Money amount must be Decimal, never float")
    return value


def _quantize(value: Decimal) -> Decimal:
    dec = _require_decimal(value)
    if not dec.is_finite():
        raise ValueError("Money amount must be finite")
    return dec.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Entry:
    kind: EntryKind | str
    amount: Decimal
    id: Any

    def __post_init__(self) -> None:
        kind = EntryKind(self.kind)
        amt = _require_decimal(self.amount)
        if not amt.is_finite() or amt <= ZERO:
            raise ValueError("Entry amount must be positive")
        exp = amt.as_tuple().exponent
        if not isinstance(exp, int) or exp < -2:
            raise ValueError("Entry amount must have at most 2 decimal places")
        object.__setattr__(self, "kind", kind)
        object.__setattr__(self, "amount", amt.quantize(CENT))


def balance(amount: Decimal, entries: Iterable[Entry]) -> Decimal:
    total = _quantize(amount)
    for entry in entries:
        entry_amount = _quantize(entry.amount)
        if entry.kind == EntryKind.PAYMENT:
            total -= entry_amount
        elif entry.kind == EntryKind.REVERSAL:
            total += entry_amount
        else:
            raise ValueError(f"Unsupported entry kind: {entry.kind!r}")
    return total.quantize(CENT)


def paid_state(amount: Decimal, balance: Decimal) -> PaidState:
    amt = _quantize(amount)
    bal = _quantize(balance)
    if bal <= ZERO:
        return PaidState.PAID
    if bal >= amt:
        return PaidState.UNPAID
    return PaidState.PARTIAL


def due_date(basis: date | None, term_days: int | None) -> date | None:
    if basis is None or term_days is None:
        return None
    return basis + timedelta(days=term_days)


def overdue_days(due: date | None, balance: Decimal, today: date) -> int | None:
    bal = _quantize(balance)
    if due is None:
        return None
    if bal <= ZERO or today <= due:
        return 0
    return (today - due).days


def check_payment(
    amount: Decimal, currency: str, receivable_currency: str, balance: Decimal
) -> None:
    amt = _require_decimal(amount)
    bal = _quantize(balance)
    if not amt.is_finite() or amt <= ZERO:
        raise ReceivableRuleError("NON_POSITIVE", "Payment amount must be positive")
    exp = amt.as_tuple().exponent
    if not isinstance(exp, int) or exp < -2:
        raise ReceivableRuleError("SCALE", "Payment amount must have at most 2 decimal places")
    if currency != receivable_currency:
        raise ReceivableRuleError("CURRENCY", "Payment currency does not match receivable")
    if amt.quantize(CENT) > bal:
        raise ReceivableRuleError("OVERPAYMENT", "Payment amount exceeds remaining balance")


def check_reversal(original: Entry, already_reversed: bool) -> None:
    if original.kind != EntryKind.PAYMENT:
        raise ReceivableRuleError("NOT_PAYMENT", "Only PAYMENT entries can be reversed")
    if already_reversed:
        raise ReceivableRuleError("ALREADY_REVERSED", "Payment entry is already reversed")


def outstanding_balance(amount: Decimal, payments: Iterable[tuple[Any, Decimal]]) -> Decimal:
    total = _quantize(amount)
    seen: set[Any] = set()
    for reference, payment_amount in payments:
        amt = _quantize(payment_amount)
        if reference in seen:
            continue
        seen.add(reference)
        total -= amt
    return total.quantize(CENT)


def days_overdue(due_date: date | None, today: date) -> int | None:
    if due_date is None:
        return None
    if today <= due_date:
        return 0
    return (today - due_date).days


def aging_bucket(days_overdue: int | None, due_date_known: bool = True) -> str:
    if not due_date_known or days_overdue is None:
        return "UNKNOWN"
    if days_overdue <= 0:
        return "CURRENT"
    if days_overdue <= 30:
        return "1-30"
    if days_overdue <= 60:
        return "31-60"
    if days_overdue <= 90:
        return "61-90"
    return "90+"
