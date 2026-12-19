"""S-37: several orders / delivery notes reach R-002…R-009 as one merged order and note; a
disagreement never turns into PASS."""

from decimal import Decimal

from payproof.domain.enums import CheckOutcome as O
from payproof.domain.enums import Currency
from payproof.domain.money import Money
from payproof.domain.multi_document import merge_deliveries, merge_orders
from payproof.domain.rules.engine import evaluate
from payproof.domain.snapshot import Delivery, DeliveryLine, Order, OrderLine
from tests.domain.builders import AZN, BUYER, OTHER, azn, delivery, order, rules, snapshot

# invoice (builder): GY-1L 800 × 9.00 and DY-5 400 × 12.00 on PO-381
PO1 = order(lines=(OrderLine("GY-1L", Decimal("500"), "ədəd", azn("9.00")),))
PO2 = order(
    po="PO-382",
    lines=(
        OrderLine("GY-1L", Decimal("300"), "ədəd", azn("9.00")),
        OrderLine("DY-5", Decimal("400"), "ədəd", azn("12.00")),
    ),
)
TS1 = delivery(lines=(DeliveryLine("GY-1L", Decimal("500")),))
TS2 = delivery(
    no="TS-5532",
    po_ref="PO-382",
    lines=(DeliveryLine("GY-1L", Decimal("300")), DeliveryLine("DY-5", Decimal("400"))),
)
POS = ["PO-381", "PO-382"]


def outcomes(orders: list[Order], notes: list[Delivery]) -> dict[str, O]:
    s = snapshot(
        order=merge_orders(orders, AZN, BUYER),
        delivery=merge_deliveries(notes, [o.po for o in orders], BUYER),
        rules=rules(require_signature=True),
        signature_reviewed=True,
    )
    return {c.rule_id: c.outcome for c in evaluate(s)}


def test_single_documents_come_back_unchanged() -> None:
    assert merge_orders([PO1], AZN, BUYER) is PO1
    assert merge_orders([], AZN, BUYER) is None
    assert merge_deliveries([TS1], ["PO-381"], BUYER) == TS1
    assert merge_deliveries([], [], BUYER) is None


def test_split_orders_and_notes_add_up_line_by_line() -> None:
    merged = merge_orders([PO1, PO2], AZN, BUYER)
    assert merged is not None and merged.po == "PO-381"
    assert {li.code: li.qty for li in merged.lines} == {"GY-1L": Decimal(800), "DY-5": 400}
    note = merge_deliveries([TS1, TS2], POS, BUYER)
    assert note is not None and (note.no, note.po_ref) == ("TS-5531, TS-5532", "PO-381")
    assert {li.code: li.qty for li in note.lines} == {"GY-1L": Decimal(800), "DY-5": 400}
    got = outcomes([PO1, PO2], [TS1, TS2])
    assert all(got[r] is O.PASS for r in ("R-002", "R-003", "R-004", "R-005", "R-006", "R-007"))


def test_different_prices_for_one_product_stop_the_price_check() -> None:
    cheaper = order(po="PO-382", lines=(OrderLine("GY-1L", Decimal("300"), "ədəd", azn("8.50")),))
    got = outcomes([PO1, cheaper], [TS1])
    assert (got["R-004"], got["R-005"], got["R-006"]) == (O.UNKNOWN, O.UNKNOWN, O.UNKNOWN)


def test_an_order_in_another_currency_is_never_compared() -> None:
    line = OrderLine("DY-5", Decimal(1), "ədəd", Money("1.00", Currency.USD))
    usd = Order("PO-382", BUYER, Currency.USD, (line,))
    merged = merge_orders([PO1, usd], AZN, BUYER)
    assert merged is not None and merged.currency is Currency.USD
    assert outcomes([PO1, usd], [TS1])["R-004"] is O.UNKNOWN


def test_another_buyer_on_any_order_or_note_fails_r003() -> None:
    assert outcomes([PO1, order(po="PO-382", customer_id=OTHER)], [TS1])["R-003"] is O.FAIL
    assert outcomes([PO1, PO2], [TS1, delivery(no="TS-9", customer_id=OTHER)])["R-003"] is O.FAIL


def test_note_problems_stay_visible_after_merging() -> None:
    assert outcomes([PO1, PO2], [TS1, delivery(no="TS-9", po_ref=None)])["R-007"] is O.UNKNOWN
    assert outcomes([PO1, PO2], [TS1, delivery(no="TS-9", po_ref="PO-999")])["R-007"] is O.UNKNOWN
    assert outcomes([PO1, PO2], [TS1, delivery(no="TS-9", signed=False)])["R-008"] is O.FAIL
    unsure = merge_deliveries([TS1, delivery(no="TS-9", signed=None)], POS, BUYER)
    assert unsure is not None and unsure.signed is None  # a person reviews it (R-008)
    unread = delivery(no="TS-9", lines=(DeliveryLine("GY-1L", None),))
    assert merge_deliveries([TS1, unread], POS, BUYER).lines[0].qty is None  # type: ignore[union-attr]


def test_no_order_and_no_note_stay_unknown_never_pass() -> None:
    """Regression: nothing linked merges to nothing, so the rules cannot PASS."""
    order, note = merge_orders([], AZN, BUYER), merge_deliveries([], [], BUYER)
    assert order is None and note is None
    got = {c.rule_id: c.outcome for c in evaluate(snapshot(order=order, delivery=note))}
    assert all(got[r] is O.UNKNOWN for r in ("R-002", "R-003", "R-004", "R-005", "R-006"))
