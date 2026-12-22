from datetime import date
from decimal import Decimal

import pytest

from payproof.domain import receivables as r


def test_acceptance_balance_and_paid_states() -> None:
    amount = Decimal("6000")
    assert r.paid_state(amount, r.balance(amount, [])) == r.PaidState.UNPAID

    entries = [
        r.Entry(r.EntryKind.PAYMENT, Decimal("2000"), "p1"),
        r.Entry(r.EntryKind.PAYMENT, Decimal("1500"), "p2"),
    ]
    rem = r.balance(amount, entries)
    assert rem == Decimal("2500.00")
    assert rem.as_tuple().exponent == -2
    assert r.paid_state(amount, rem) == r.PaidState.PARTIAL

    entries.append(r.Entry(r.EntryKind.PAYMENT, Decimal("2500"), "p3"))
    rem_final = r.balance(amount, entries)
    assert rem_final == Decimal("0.00")
    assert r.paid_state(amount, rem_final) == r.PaidState.PAID

    entries.append(r.Entry(r.EntryKind.REVERSAL, Decimal("1500"), "r1"))
    assert r.balance(amount, entries) == Decimal("1500.00")


def test_due_date_and_overdue_days() -> None:
    basis = date(2026, 1, 10)
    assert r.due_date(basis, 30) == date(2026, 2, 9)
    assert r.due_date(None, 30) is None
    assert r.due_date(basis, None) is None

    assert r.overdue_days(None, Decimal("2500"), date(2026, 3, 1)) is None
    assert r.overdue_days(date(2026, 2, 9), Decimal("0"), date(2026, 3, 1)) == 0
    assert r.overdue_days(date(2026, 2, 9), Decimal("2500"), date(2026, 2, 9)) == 0
    assert r.overdue_days(date(2026, 2, 9), Decimal("2500"), date(2026, 2, 19)) == 10


@pytest.mark.parametrize(
    ("amount", "currency", "expected"),
    [
        (Decimal("0"), "AZN", "NON_POSITIVE"),
        (Decimal("-10"), "AZN", "NON_POSITIVE"),
        (Decimal("10.001"), "AZN", "SCALE"),
        (Decimal("100"), "USD", "CURRENCY"),
        (Decimal("2500.01"), "AZN", "OVERPAYMENT"),
    ],
)
def test_check_payment_refusals(amount: Decimal, currency: str, expected: str) -> None:
    with pytest.raises(r.ReceivableRuleError) as exc:
        r.check_payment(amount, currency, "AZN", Decimal("2500.00"))
    assert exc.value.code == expected


def test_check_payment_valid_and_float_rejected() -> None:
    r.check_payment(Decimal("2500.00"), "AZN", "AZN", Decimal("2500.00"))
    with pytest.raises(TypeError):
        r.check_payment(10.0, "AZN", "AZN", Decimal("2500.00"))  # type: ignore[arg-type]


def test_check_reversal_rules() -> None:
    payment = r.Entry("PAYMENT", Decimal("500"), "p1")
    reversal = r.Entry("REVERSAL", Decimal("500"), "r1")
    r.check_reversal(payment, False)

    with pytest.raises(r.ReceivableRuleError) as exc_not_payment:
        r.check_reversal(reversal, False)
    assert exc_not_payment.value.code == "NOT_PAYMENT"

    with pytest.raises(r.ReceivableRuleError) as exc_already:
        r.check_reversal(payment, True)
    assert exc_already.value.code == "ALREADY_REVERSED"
