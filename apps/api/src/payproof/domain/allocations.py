"""Quantity allocations between order, delivery and invoice lines (B-37a). Pure: no I/O."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class AllocationStatus(StrEnum):
    """Internal (not in openapi.yaml). Only `active` rows of the current version count."""

    ACTIVE = "active"
    RELEASED = "released"  # cancelled: the package or the link no longer uses the quantity
    SUPERSEDED = "superseded"  # replaced by an allocation of a newer package version


@dataclass(frozen=True)
class AllocationEntry:
    """One allocation row with the state of its package, as read by the service layer."""

    qty: Decimal
    unit: str | None  # None: the documents do not state it; never merged with a known unit
    status: AllocationStatus
    package_version: int  # the version that made the allocation
    current_package_version: int
    package_deleted: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.qty, Decimal):
            raise TypeError("allocation qty must be Decimal")


def counts(entry: AllocationEntry) -> bool:
    """Cancelled, superseded, stale-version and deleted-package rows never use quantity."""
    return (
        entry.status == AllocationStatus.ACTIVE
        and entry.package_version == entry.current_package_version
        and not entry.package_deleted
    )


def allocated_by_unit(entries: Iterable[AllocationEntry]) -> dict[str | None, Decimal]:
    """Allocated quantity per unit; units are never converted or added together."""
    totals: dict[str | None, Decimal] = {}
    for entry in entries:
        if counts(entry):
            totals[entry.unit] = totals.get(entry.unit, Decimal(0)) + entry.qty
    return totals
