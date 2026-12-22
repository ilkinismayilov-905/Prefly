import itertools
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from payproof.domain.reminders import plan_reminder_dates, reminder_idempotency_key


def test_zero_balance_returns_empty() -> None:
    result = plan_reminder_dates(
        due_date=date(2026, 5, 1),
        balance=Decimal("0.00"),
        company_timezone="Asia/Baku",
        today=date(2026, 5, 25),
        interval_days=7,
    )
    assert result == []


def test_unknown_due_date_returns_empty() -> None:
    result = plan_reminder_dates(
        due_date=None,
        balance=Decimal("250.00"),
        company_timezone="Asia/Baku",
        today=date(2026, 5, 25),
        interval_days=7,
    )
    assert result == []


def test_interval_spacing() -> None:
    result = plan_reminder_dates(
        due_date=date(2026, 5, 1),
        balance=Decimal("125.50"),
        company_timezone="UTC",
        today=date(2026, 5, 25),
        interval_days=7,
    )
    assert result == [date(2026, 5, 8), date(2026, 5, 15), date(2026, 5, 22)]
    assert all(b - a == timedelta(days=7) for a, b in itertools.pairwise(result))


def test_timezone_aware_today_uses_company_timezone() -> None:
    utc_moment = datetime(2026, 5, 7, 22, 0, tzinfo=UTC)
    baku_dates = plan_reminder_dates(
        due_date=date(2026, 5, 1),
        balance=Decimal("50.00"),
        company_timezone="Asia/Baku",
        today=utc_moment,
        interval_days=7,
    )
    ny_dates = plan_reminder_dates(
        due_date=date(2026, 5, 1),
        balance=Decimal("50.00"),
        company_timezone="America/New_York",
        today=utc_moment,
        interval_days=7,
    )
    assert baku_dates == [date(2026, 5, 8)]
    assert ny_dates == []


def test_naive_datetime_today_rejected() -> None:
    with pytest.raises(ValueError):
        plan_reminder_dates(
            due_date=date(2026, 5, 1),
            balance=Decimal("50.00"),
            company_timezone="Asia/Baku",
            today=datetime(2026, 5, 8, 10, 0, tzinfo=UTC).replace(tzinfo=None),
            interval_days=7,
        )


def test_repeated_idempotency_key_calls_identical() -> None:
    first = reminder_idempotency_key("rec-101", date(2026, 5, 8))
    second = reminder_idempotency_key("rec-101", date(2026, 5, 8))
    assert first == "rec-101:2026-05-08"
    assert first == second


@pytest.mark.parametrize("bad_balance", [100.0, 0.0])
def test_float_money_rejected(bad_balance: float) -> None:
    with pytest.raises(TypeError):
        plan_reminder_dates(
            due_date=date(2026, 5, 1),
            balance=bad_balance,  # type: ignore[arg-type]
            company_timezone="UTC",
            today=date(2026, 5, 20),
            interval_days=7,
        )


@pytest.mark.parametrize("bad_tz", ["", "Mars/Olympus"])
def test_invalid_timezone_rejected(bad_tz: str) -> None:
    with pytest.raises(ValueError):
        plan_reminder_dates(
            due_date=date(2026, 5, 1),
            balance=Decimal("10.00"),
            company_timezone=bad_tz,
            today=date(2026, 5, 20),
            interval_days=7,
        )
