from dataclasses import FrozenInstanceError
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from payproof.domain.reminder_drafts import (
    DRAFT_STATUS,
    ReminderDraft,
    build_reminder_draft,
)


def _build(**overrides: Any) -> ReminderDraft:
    params: dict[str, Any] = {
        "receivable_id": "rec-001",
        "customer_name": "Baku Trade LLC",
        "currency": "AZN",
        "balance": Decimal("250.75"),
        "due_date": date(2026, 5, 1),
        "today": date(2026, 5, 10),
    }
    params.update(overrides)
    return build_reminder_draft(**params)


def test_valid_overdue_call_returns_draft_with_details() -> None:
    draft = _build()

    assert isinstance(draft, ReminderDraft)
    assert draft.receivable_id == "rec-001"
    assert draft.status == DRAFT_STATUS == "DRAFT"
    assert "250.75" in draft.subject
    assert "AZN" in draft.subject
    assert "250.75" in draft.body
    assert "AZN" in draft.body
    assert "2026-05-01" in draft.body


def test_body_contains_customer_name() -> None:
    draft = _build(customer_name="Caspian Logistics MMC")

    assert "Caspian Logistics MMC" in draft.body


def test_float_balance_raises_type_error() -> None:
    with pytest.raises(TypeError):
        _build(balance=250.75)


@pytest.mark.parametrize(
    "balance",
    [Decimal("0"), Decimal("0.00"), Decimal("-0.01"), Decimal("-150.00")],
)
def test_zero_and_negative_balance_raise_value_error(balance: Decimal) -> None:
    with pytest.raises(ValueError):
        _build(balance=balance)


def test_due_date_after_today_raises_value_error() -> None:
    with pytest.raises(ValueError):
        _build(due_date=date(2026, 5, 11), today=date(2026, 5, 10))


def test_due_date_equal_to_today_is_allowed() -> None:
    draft = _build(due_date=date(2026, 5, 10), today=date(2026, 5, 10))

    assert draft.status == "DRAFT"
    assert "2026-05-10" in draft.body


@pytest.mark.parametrize("customer_name", ["", "   "])
def test_empty_customer_name_raises_value_error(customer_name: str) -> None:
    with pytest.raises(ValueError):
        _build(customer_name=customer_name)


def test_receivable_id_none_raises_value_error() -> None:
    with pytest.raises(ValueError):
        _build(receivable_id=None)


def test_result_is_frozen_and_assignment_raises() -> None:
    draft = _build()

    with pytest.raises(FrozenInstanceError):
        draft.status = "SENT"  # type: ignore[misc]
