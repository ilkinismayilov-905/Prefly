"""B-41 money over the dashboard's (already filtered) package states: every package counted
once, money per currency only (AZN and USD are never summed), a difference without evidence is
a data gap — never a saving."""

from collections.abc import Iterable

from payproof.domain.enums import CheckOutcome, Currency, PackageStatus
from payproof.domain.money import Money
from payproof.schemas import metrics as m
from payproof.schemas import packages as s
from payproof.services.package_query import PackageState

OPEN = frozenset({PackageStatus.NEEDS_FIX, PackageStatus.NEEDS_REVIEW})
MEASURABLE_RULE = "R-005"  # the only money rule that stores an evidence-backed difference


def per_currency(states: Iterable[PackageState]) -> list[s.CurrencyTotal]:
    """Invoice totals per currency (never converted or summed across); no total, no entry."""
    sums: dict[Currency, list[Money]] = {}
    for st in states:
        if st.total is not None:
            sums.setdefault(st.total.currency, []).append(st.total)
    return [
        s.CurrencyTotal(total=s.Money.of(Money.sum(v, cur)), package_count=len(v))
        for cur, v in sorted(sums.items())
    ]


def _mismatch(st: PackageState) -> Money | None:
    for b in st.blockers:
        diff = b.data.get("line_difference") if b.rule_id == MEASURABLE_RULE else None
        if b.outcome is CheckOutcome.FAIL and diff:
            return abs(Money(diff["amount"], Currency(diff["currency"])))
    return None


def blocked_value(states: Iterable[PackageState]) -> m.BlockedValue:
    """Full invoice value of the blocked packages, apart from the measurable mismatch."""
    blocked = [st for st in states if st.status in OPEN]
    diffs: dict[Currency, list[Money]] = {}
    for st in blocked:
        if (d := _mismatch(st)) is not None:
            diffs.setdefault(d.currency, []).append(d)
    measured = sum(len(v) for v in diffs.values())
    return m.BlockedValue(
        package_count=len(blocked),
        invoice_value=per_currency(blocked),
        measurable_mismatch=[
            m.MismatchTotal(amount=s.Money.of(Money.sum(v, cur)), package_count=len(v))
            for cur, v in sorted(diffs.items())
        ],
        unmeasured_package_count=len(blocked) - measured,
        data_gap=measured < len(blocked),
    )
