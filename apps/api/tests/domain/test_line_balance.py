from decimal import Decimal

from payproof.domain.enums import Currency
from payproof.domain.line_balance import LineBalance, OrderedLine, check_balance, line_balances
from payproof.domain.matching import MatchCode, Violation
from payproof.domain.money import Money

KEY = ("P-1", "ədəd")
D = Decimal


def ordered(qty: str, price: str = "8", unit: str | None = "ədəd") -> list[OrderedLine]:
    return [OrderedLine("P-1", unit, D(qty), Money(price, Currency.AZN))]


def one(
    qty: str, received: str, previous: str = "0", current: str = "0", price: str = "8"
) -> LineBalance:
    balances, violations = line_balances(
        ordered(qty, price), {KEY: D(received)}, {KEY: D(previous)}, {KEY: D(current)}
    )
    assert violations == []
    (balance,) = balances
    return balance


def test_quantities_are_kept_apart() -> None:
    b = one("1000", "1000", previous="600", current="300")
    got = (b.ordered, b.received, b.previously_invoiced, b.currently_allocated)
    assert got == (D(1000), D(1000), D(600), D(300))
    assert (b.billable, b.remaining, b.over_allocated, b.undelivered) == (
        D(400),
        D(100),
        D(0),
        D(0),
    )


def test_deliveries_of_400_350_250_cover_1000_ordered() -> None:
    b = one("1000", "1000", current="1000")
    assert b.undelivered == 0 and b.over_allocated == 0
    assert check_balance(b, partial_delivery_allowed=False) == []


def test_shortage_of_50_and_difference_of_400_azn() -> None:
    # Stage 07: 500 ordered, 450 delivered, 500 invoiced at 8 AZN
    b = one("500", "450", current="500")
    assert b.undelivered == D(50) and b.over_allocated == D(50)
    assert b.difference == Money("400", Currency.AZN)
    assert str(b.difference) == "400.00"
    assert check_balance(b, partial_delivery_allowed=True) == [
        Violation(MatchCode.OVER_ALLOCATION, "P-1", "ədəd", excess=D(50))
    ]


def test_invoicing_450_needs_partial_delivery_to_be_permitted() -> None:
    b = one("500", "450", current="450")
    assert b.over_allocated == 0 and b.difference == Money("0", Currency.AZN)
    assert check_balance(b, partial_delivery_allowed=True) == []
    assert check_balance(b, partial_delivery_allowed=False) == [
        Violation(MatchCode.PARTIAL_DELIVERY, "P-1", "ədəd", excess=D(50))
    ]


def test_second_invoice_of_500_after_600_of_1000_is_100_over() -> None:
    b = one("1000", "1000", previous="600", current="500")
    assert b.over_allocated == D(100) and b.remaining == 0
    assert b.difference == Money("800", Currency.AZN)


def test_receiving_more_than_ordered_does_not_raise_the_limit() -> None:
    assert one("100", "120", current="110").over_allocated == D(10)


def test_quantity_in_another_unit_is_a_unit_mismatch_not_a_conversion() -> None:
    balances, violations = line_balances(ordered("10"), {("P-1", "kq"): D("10")}, {}, {})
    assert balances[0].received == 0
    assert violations == [Violation(MatchCode.UNIT_MISMATCH, "P-1", "kq")]


def test_unstated_unit_does_not_match_a_stated_one() -> None:
    _, violations = line_balances(ordered("10"), {}, {}, {("P-1", None): D("4")})
    assert violations == [Violation(MatchCode.UNIT_MISMATCH, "P-1", None)]


def test_product_that_was_not_ordered_is_a_product_mismatch() -> None:
    _, violations = line_balances(ordered("10"), {}, {("P-9", "ədəd"): D("1")}, {})
    assert violations == [Violation(MatchCode.PRODUCT_MISMATCH, "P-9", "ədəd")]
