"""Per-line balance of one purchase order (B-37b). Pure: no I/O, Decimal only."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from payproof.domain.matching import LineKey, MatchCode, Violation, check_qty
from payproof.domain.money import Money

_ZERO = Decimal(0)


@dataclass(frozen=True)
class OrderedLine:
    product_code: str
    unit: str | None
    qty: Decimal
    unit_price: Money

    def __post_init__(self) -> None:
        check_qty(self.qty)


@dataclass(frozen=True)
class LineBalance:
    """Ordered, received, previously invoiced and currently allocated, kept apart."""

    product_code: str
    unit: str | None
    ordered: Decimal
    received: Decimal
    previously_invoiced: Decimal  # counting allocations of other packages / invoices
    currently_allocated: Decimal  # this package's current version
    unit_price: Money

    @property
    def billable(self) -> Decimal:
        """Still invoiceable: received and ordered (whichever is lower) minus earlier invoices."""
        return max(min(self.ordered, self.received) - self.previously_invoiced, _ZERO)

    @property
    def remaining(self) -> Decimal:
        return max(self.billable - self.currently_allocated, _ZERO)

    @property
    def over_allocated(self) -> Decimal:
        return max(self.currently_allocated - self.billable, _ZERO)

    @property
    def undelivered(self) -> Decimal:
        return max(self.ordered - self.received, _ZERO)

    @property
    def difference(self) -> Money:
        """Amount billed for the over-allocated quantity, in the order's currency."""
        return self.unit_price * self.over_allocated


def line_balances(
    ordered: Iterable[OrderedLine],
    received: Mapping[LineKey, Decimal],
    previously_invoiced: Mapping[LineKey, Decimal],
    currently_allocated: Mapping[LineKey, Decimal],
) -> tuple[list[LineBalance], list[Violation]]:
    """Balances per ordered line; quantities under any other key are violations, never merged."""
    lines = {(o.product_code, o.unit): o for o in ordered}
    balances = [
        LineBalance(
            product_code=o.product_code,
            unit=o.unit,
            ordered=o.qty,
            received=received.get(key, _ZERO),
            previously_invoiced=previously_invoiced.get(key, _ZERO),
            currently_allocated=currently_allocated.get(key, _ZERO),
            unit_price=o.unit_price,
        )
        for key, o in lines.items()
    ]
    products = {product for product, _ in lines}
    violations: list[Violation] = []
    for source in (received, previously_invoiced, currently_allocated):
        for key in source:
            if key in lines:
                continue
            code = MatchCode.UNIT_MISMATCH if key[0] in products else MatchCode.PRODUCT_MISMATCH
            violation = Violation(code, *key)
            if violation not in violations:
                violations.append(violation)
    return balances, violations


def check_balance(balance: LineBalance, *, partial_delivery_allowed: bool) -> list[Violation]:
    key = (balance.product_code, balance.unit)
    violations: list[Violation] = []
    if balance.over_allocated:
        violations.append(Violation(MatchCode.OVER_ALLOCATION, *key, excess=balance.over_allocated))
    if not partial_delivery_allowed and balance.currently_allocated and balance.undelivered:
        violations.append(Violation(MatchCode.PARTIAL_DELIVERY, *key, excess=balance.undelivered))
    return violations
