from decimal import Decimal

import pytest

from payproof.domain.allocations import (
    AllocationEntry,
    AllocationStatus,
    allocated_by_unit,
    counts,
)

ACTIVE, RELEASED, SUPERSEDED = AllocationStatus


def entry(qty: str, /, **over: object) -> AllocationEntry:
    fields: dict[str, object] = {
        "qty": Decimal(qty),
        "unit": "ədəd",
        "status": ACTIVE,
        "package_version": 2,
        "current_package_version": 2,
        "package_deleted": False,
    }
    fields.update(over)
    return AllocationEntry(**fields)  # type: ignore[arg-type]


def test_active_allocations_of_the_current_version_add_up_exactly() -> None:
    # Stage 07: 400 + 350 + 250 delivered cover an order of 1 000
    got = allocated_by_unit([entry("400"), entry("350"), entry("250")])
    assert got == {"ədəd": Decimal("1000")}
    assert allocated_by_unit([entry("0.1"), entry("0.2")]) == {"ədəd": Decimal("0.3")}


@pytest.mark.parametrize(
    "excluded",
    [
        {"status": RELEASED},  # cancelled
        {"status": SUPERSEDED},  # replaced by a newer allocation
        {"package_version": 1},  # left behind by a new package version
        {"package_deleted": True},
    ],
)
def test_cancelled_superseded_and_stale_rows_do_not_count(excluded: dict[str, object]) -> None:
    assert not counts(entry("500", **excluded))
    assert allocated_by_unit([entry("450"), entry("500", **excluded)]) == {"ədəd": Decimal("450")}


def test_units_are_never_added_together() -> None:
    got = allocated_by_unit([entry("2", unit="ədəd"), entry("3", unit="kq"), entry("1", unit=None)])
    assert got == {"ədəd": Decimal("2"), "kq": Decimal("3"), None: Decimal("1")}


def test_nothing_allocated_is_an_empty_result() -> None:
    assert allocated_by_unit([entry("5", status=RELEASED)]) == {}


def test_float_quantity_is_rejected() -> None:
    with pytest.raises(TypeError):
        entry("1", qty=1.5)
