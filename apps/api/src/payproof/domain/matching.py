"""Order / delivery / invoice line matching (B-37b). Pure: no I/O, Decimal only.

Lines are matched by (product_code, unit). Units are never converted: a missing conversion is
a UNIT_MISMATCH violation, not a guess. Business problems are returned as violations.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

LineKey = tuple[str, str | None]  # (product_code, unit); unit None: the document does not state it


class MatchCode(StrEnum):
    """Internal (not in openapi.yaml). Every code blocks the allocation."""

    DUPLICATE_CONFLICT = "DUPLICATE_CONFLICT"  # two copies of one delivery note disagree
    PARTIAL_DELIVERY = "PARTIAL_DELIVERY"  # billed before full delivery where not permitted
    OVER_ALLOCATION = "OVER_ALLOCATION"
    QTY_UNKNOWN = "QTY_UNKNOWN"  # a line quantity was not read: cannot be verified
    UNIT_MISMATCH = "UNIT_MISMATCH"
    PRODUCT_MISMATCH = "PRODUCT_MISMATCH"
    BUYER_MISMATCH = "BUYER_MISMATCH"
    CURRENCY_MISMATCH = "CURRENCY_MISMATCH"
    LINE_NOT_IN_PACKAGE = "LINE_NOT_IN_PACKAGE"


@dataclass(frozen=True)
class Violation:
    code: MatchCode
    product_code: str | None = None
    unit: str | None = None
    line_id: str | None = None
    excess: Decimal | None = None  # quantity above the limit, when the code is about quantity


def check_qty(value: object, name: str = "qty") -> None:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise TypeError(f"{name} must be a finite Decimal")


@dataclass(frozen=True)
class DeliveryLine:
    note_identity: str  # the same document (content identity) however many times it is uploaded
    product_code: str
    unit: str | None
    qty: Decimal

    def __post_init__(self) -> None:
        check_qty(self.qty)


@dataclass(frozen=True)
class Received:
    by_line: dict[LineKey, Decimal]
    violations: tuple[Violation, ...]


def received_by_line(lines: Iterable[DeliveryLine]) -> Received:
    """Accepted quantity per line over all delivery notes; a duplicate note counts once."""
    seen: dict[tuple[str, str, str | None], Decimal] = {}
    totals: dict[LineKey, Decimal] = {}
    violations: list[Violation] = []
    for line in lines:
        key: LineKey = (line.product_code, line.unit)
        copy = (line.note_identity, *key)
        if copy in seen:
            if seen[copy] != line.qty:
                violations.append(Violation(MatchCode.DUPLICATE_CONFLICT, *key))
            continue
        seen[copy] = line.qty
        totals[key] = totals.get(key, Decimal(0)) + line.qty
    return Received(totals, tuple(violations))
