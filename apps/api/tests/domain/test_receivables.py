from datetime import date
from decimal import Decimal

import pytest

from payproof.domain import receivables as r
from payproof.domain.receivables import aging_bucket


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


def test_aging_bucket_boundaries() -> None:
    assert aging_bucket(0, due_date_known=True) == "CURRENT"
    assert aging_bucket(1, due_date_known=True) == "1-30"
    assert aging_bucket(30, due_date_known=True) == "1-30"
    assert aging_bucket(31, due_date_known=True) == "31-60"
    assert aging_bucket(60, due_date_known=True) == "31-60"
    assert aging_bucket(61, due_date_known=True) == "61-90"
    assert aging_bucket(90, due_date_known=True) == "61-90"
    assert aging_bucket(91, due_date_known=True) == "90+"
    assert aging_bucket(0, due_date_known=False) == "UNKNOWN"


def test_outstanding_balance_deduplicates_references() -> None:
    payments = [
        ("ref-1", Decimal("120.50")),
        ("ref-1", Decimal("120.50")),
        ("ref-2", Decimal("79.50")),
        ("ref-1", Decimal("999.00")),
    ]
    rem = r.outstanding_balance(Decimal("300"), payments)
    assert rem == Decimal("100.00")
    assert rem.as_tuple().exponent == -2

    settled = r.outstanding_balance(
        Decimal("200.00"),
        iter(
            [
                ("ref-1", Decimal("120.50")),
                ("ref-1", Decimal("50.00")),
                ("ref-2", Decimal("79.50")),
            ]
        ),
    )
    assert settled == Decimal("0.00")
    assert settled.as_tuple().exponent == -2


def test_exact_decimal_amounts_and_validation() -> None:
    rem = r.outstanding_balance(
        Decimal("0.30"),
        [("p1", Decimal("0.10")), ("p2", Decimal("0.20"))],
    )
    assert rem == Decimal("0.00")
    assert rem.as_tuple().exponent == -2
    assert r.outstanding_balance(Decimal("10.005"), []) == Decimal("10.01")

    entries = [
        r.Entry(r.EntryKind.PAYMENT, Decimal("33.33"), "e1"),
        r.Entry(r.EntryKind.PAYMENT, Decimal("66.67"), "e2"),
    ]
    assert r.balance(Decimal("100"), entries) == Decimal("0.00")

    cent_entry = r.Entry(r.EntryKind.PAYMENT, Decimal("0.01"), "e3")
    assert cent_entry.amount == Decimal("0.01")
    whole_entry = r.Entry(r.EntryKind.PAYMENT, Decimal("5"), "e4")
    assert whole_entry.amount == Decimal("5.00")
    assert whole_entry.amount.as_tuple().exponent == -2
    assert (
        r.paid_state(Decimal("10.00"), r.balance(Decimal("10.00"), [cent_entry]))
        == r.PaidState.PARTIAL
    )

    r.check_payment(Decimal("0.01"), "AZN", "AZN", Decimal("0.01"))
    with pytest.raises(r.ReceivableRuleError) as exc_over:
        r.check_payment(Decimal("0.02"), "AZN", "AZN", Decimal("0.01"))
    assert exc_over.value.code == "OVERPAYMENT"

    for bad_amount in (Decimal("0"), Decimal("-0.01"), Decimal("1.005"), Decimal("NaN")):
        with pytest.raises(ValueError):
            r.Entry(r.EntryKind.PAYMENT, bad_amount, "bad")

    with pytest.raises(TypeError):
        r.outstanding_balance(100.0, [])  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        r.outstanding_balance(Decimal("100.00"), [("p1", 10.0)])  # type: ignore[list-item]
    with pytest.raises(TypeError):
        r.balance(100.0, [])  # type: ignore[arg-type]


def test_missing_future_and_current_dates() -> None:
    today = date(2026, 3, 15)
    future_due = date(2026, 3, 25)

    assert r.due_date(None, None) is None
    assert r.days_overdue(None, today) is None
    assert r.overdue_days(None, Decimal("100.00"), today) is None
    assert r.overdue_days(None, Decimal("0.00"), today) is None
    assert aging_bucket(r.days_overdue(None, today)) == "UNKNOWN"
    assert aging_bucket(15, due_date_known=False) == "UNKNOWN"

    assert r.days_overdue(future_due, today) == 0
    assert r.overdue_days(future_due, Decimal("100.00"), today) == 0
    assert aging_bucket(r.days_overdue(future_due, today)) == "CURRENT"
    assert aging_bucket(-5, due_date_known=True) == "CURRENT"

    assert r.due_date(today, 0) == today
    assert r.days_overdue(today, today) == 0
    assert r.overdue_days(today, Decimal("100.00"), today) == 0
    assert aging_bucket(r.days_overdue(today, today)) == "CURRENT"


@pytest.mark.parametrize(
    ("due", "expected_days", "expected_bucket"),
    [
        (date(2026, 3, 14), 1, "1-30"),
        (date(2026, 2, 13), 30, "1-30"),
        (date(2026, 2, 12), 31, "31-60"),
        (date(2026, 1, 14), 60, "31-60"),
        (date(2026, 1, 13), 61, "61-90"),
        (date(2025, 12, 15), 90, "61-90"),
        (date(2025, 12, 14), 91, "90+"),
    ],
)
def test_overdue_dates_and_aging_buckets(
    due: date, expected_days: int, expected_bucket: str
) -> None:
    today = date(2026, 3, 15)
    days = r.days_overdue(due, today)
    assert days == expected_days
    assert r.overdue_days(due, Decimal("0.01"), today) == expected_days
    assert r.overdue_days(due, Decimal("0.00"), today) == 0
    assert aging_bucket(days) == expected_bucket
