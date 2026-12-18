"""Checks for allocations between order, delivery and invoice lines (B-37b). Pure: no I/O.

One order line may be split across invoices and one invoice line across orders; the sum on
every line, with what other packages already use, must stay within the line's quantity.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from payproof.domain.enums import Currency
from payproof.domain.matching import MatchCode, Violation, check_qty


@dataclass(frozen=True)
class LineRef:
    """An order, invoice or delivery line as the allocation checks see it."""

    line_id: str
    product_code: str
    unit: str | None
    qty: Decimal | None  # None: not read from the document
    buyer_id: str | None
    currency: Currency | None  # delivery lines carry none


@dataclass(frozen=True)
class PackageScope:
    package_id: str
    line_ids: frozenset[str]  # lines of the documents the package's current version uses


@dataclass(frozen=True)
class ProposedAllocation:
    package_id: str
    order_line_id: str
    invoice_line_id: str
    delivery_line_id: str | None
    qty: Decimal
    unit: str | None

    def __post_init__(self) -> None:
        check_qty(self.qty)

    @property
    def line_ids(self) -> list[str]:
        ids = [self.order_line_id, self.invoice_line_id]
        return [*ids, self.delivery_line_id] if self.delivery_line_id else ids


def _mismatches(a: ProposedAllocation, refs: list[LineRef]) -> list[MatchCode]:
    order, invoice = refs[0], refs[1]
    codes = []
    if len({r.product_code for r in refs}) > 1:
        codes.append(MatchCode.PRODUCT_MISMATCH)
    if len({a.unit, *(r.unit for r in refs)}) > 1:
        codes.append(MatchCode.UNIT_MISMATCH)
    buyers = {r.buyer_id for r in refs if r.buyer_id is not None}  # delivery buyer may be unread
    if order.buyer_id is None or invoice.buyer_id is None or len(buyers) > 1:
        codes.append(MatchCode.BUYER_MISMATCH)
    if order.currency is None or order.currency != invoice.currency:
        codes.append(MatchCode.CURRENCY_MISMATCH)
    return codes


def check_allocations(
    scope: PackageScope,
    allocations: Iterable[ProposedAllocation],
    lines: Mapping[str, LineRef],
    used_elsewhere: Mapping[str, Decimal],
) -> list[Violation]:
    """Violations of the package's allocations; an empty list means they may be saved."""
    violations: list[Violation] = []
    used: dict[str, Decimal] = {}
    for a in allocations:
        outside = [i for i in a.line_ids if i not in scope.line_ids or i not in lines]
        if a.package_id != scope.package_id or outside:
            line_id = outside[0] if outside else a.order_line_id
            violations.append(Violation(MatchCode.LINE_NOT_IN_PACKAGE, line_id=line_id))
            continue
        refs = [lines[i] for i in a.line_ids]
        for code in _mismatches(a, refs):
            violations.append(Violation(code, refs[0].product_code, a.unit, a.order_line_id))
        for line_id in a.line_ids:
            used[line_id] = used.get(line_id, Decimal(0)) + a.qty
    for line_id, qty in used.items():
        line = lines[line_id]
        key = (line.product_code, line.unit)
        if line.qty is None:
            violations.append(Violation(MatchCode.QTY_UNKNOWN, *key, line_id=line_id))
            continue
        excess = qty + used_elsewhere.get(line_id, Decimal(0)) - line.qty
        if excess > 0:
            violations.append(Violation(MatchCode.OVER_ALLOCATION, *key, line_id, excess))
    return violations
