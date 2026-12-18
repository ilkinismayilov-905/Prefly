from dataclasses import replace
from decimal import Decimal

from payproof.domain.allocation_checks import (
    LineRef,
    PackageScope,
    ProposedAllocation,
    check_allocations,
)
from payproof.domain.enums import Currency
from payproof.domain.matching import MatchCode, Violation

D = Decimal
AZN = Currency.AZN


def ref(line_id: str, qty: str | None, **over: object) -> LineRef:
    base = LineRef(line_id, "P-1", "ədəd", D(qty) if qty else None, "buyer-1", AZN)
    return replace(base, **over)  # type: ignore[arg-type]


LINES = {
    r.line_id: r
    for r in [
        ref("po1", "1000"),
        ref("po2", "200"),
        ref("inv", "300"),
        ref("ts", "1000", currency=None),  # delivery notes carry no currency
        ref("other-pkg", "10"),
    ]
}
SCOPE = PackageScope("pkg", frozenset({"po1", "po2", "inv", "ts"}))


def alloc(order: str, qty: str, delivery: str | None = None, **over: object) -> ProposedAllocation:
    base = ProposedAllocation("pkg", order, "inv", delivery, D(qty), "ədəd")
    return replace(base, **over)  # type: ignore[arg-type]


def check(
    *allocs: ProposedAllocation, elsewhere: dict[str, Decimal] | None = None
) -> list[Violation]:
    return check_allocations(SCOPE, allocs, LINES, elsewhere or {})


def test_one_purchase_order_split_across_invoices() -> None:
    # 600 of po1 already billed by another invoice; this one takes 300 more
    assert check(alloc("po1", "300", delivery="ts"), elsewhere={"po1": D(600), "ts": D(600)}) == []
    assert check(alloc("po1", "300"), elsewhere={"po1": D(800)}) == [
        Violation(MatchCode.OVER_ALLOCATION, "P-1", "ədəd", line_id="po1", excess=D(100))
    ]


def test_one_invoice_split_across_purchase_orders() -> None:
    assert check(alloc("po1", "200"), alloc("po2", "100")) == []
    assert check(alloc("po1", "200"), alloc("po2", "150")) == [
        Violation(MatchCode.OVER_ALLOCATION, "P-1", "ədəd", line_id="inv", excess=D(50))
    ]


def test_delivery_line_cannot_be_used_beyond_its_quantity() -> None:
    got = check(alloc("po1", "300", delivery="ts"), elsewhere={"ts": D(800)})
    assert got == [Violation(MatchCode.OVER_ALLOCATION, "P-1", "ədəd", line_id="ts", excess=D(100))]


def test_lines_outside_the_package_are_rejected() -> None:
    assert check(alloc("other-pkg", "1")) == [
        Violation(MatchCode.LINE_NOT_IN_PACKAGE, line_id="other-pkg")
    ]
    assert check(alloc("missing", "1")) == [
        Violation(MatchCode.LINE_NOT_IN_PACKAGE, line_id="missing")
    ]
    assert check(alloc("po1", "1", package_id="pkg-2")) == [
        Violation(MatchCode.LINE_NOT_IN_PACKAGE, line_id="po1")
    ]


def test_unit_is_never_converted() -> None:
    assert check(alloc("po1", "1", unit="kq")) == [
        Violation(MatchCode.UNIT_MISMATCH, "P-1", "kq", line_id="po1")
    ]
    lines = {**LINES, "po1": ref("po1", "1000", unit=None)}
    got = check_allocations(SCOPE, [alloc("po1", "1")], lines, {})
    assert got == [Violation(MatchCode.UNIT_MISMATCH, "P-1", "ədəd", line_id="po1")]


def test_product_buyer_and_currency_must_agree() -> None:
    # an unread buyer or currency is never assumed to match either
    cases: list[tuple[MatchCode, dict[str, object]]] = [
        (MatchCode.PRODUCT_MISMATCH, {"product_code": "P-2"}),
        (MatchCode.BUYER_MISMATCH, {"buyer_id": "buyer-2"}),
        (MatchCode.BUYER_MISMATCH, {"buyer_id": None}),
        (MatchCode.CURRENCY_MISMATCH, {"currency": Currency.USD}),
        (MatchCode.CURRENCY_MISMATCH, {"currency": None}),
    ]
    for code, over in cases:
        lines = {**LINES, "inv": ref("inv", "300", **over)}
        got = check_allocations(SCOPE, [alloc("po1", "1")], lines, {})
        assert [v.code for v in got] == [code], over


def test_unread_quantity_blocks_instead_of_passing() -> None:
    lines = {**LINES, "inv": ref("inv", None)}
    got = check_allocations(SCOPE, [alloc("po1", "1")], lines, {})
    assert got == [Violation(MatchCode.QTY_UNKNOWN, "P-1", "ədəd", line_id="inv")]
