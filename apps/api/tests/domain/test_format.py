from decimal import Decimal

import pytest

from payproof.domain.enums import Currency
from payproof.domain.format import csv_cell, format_money, format_qty
from payproof.domain.money import Money


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        ("12000.00", "12.000,00 AZN"),
        ("9.5", "9,50 AZN"),
        ("0", "0,00 AZN"),
        ("-500.00", "−500,00 AZN"),
        ("1234567.89", "1.234.567,89 AZN"),
    ],
)
def test_money_like_the_prototype(amount: str, text: str) -> None:
    assert format_money(Money(amount, Currency.AZN)) == text


@pytest.mark.parametrize(
    ("qty", "text"),
    [("1200", "1.200"), ("12.500", "12,5"), ("0.125", "0,125"), ("800", "800"), ("7.000", "7")],
)
def test_quantity_like_the_prototype(qty: str, text: str) -> None:
    assert format_qty(Decimal(qty)) == text


@pytest.mark.parametrize(
    ("amount", "qty", "money_text", "qty_text"),
    [
        ("12000.00", "1200", "12,000.00 AZN", "1,200"),
        ("-1234567.89", "12.500", "−1,234,567.89 AZN", "12.5"),
    ],
)
def test_english_grouping(amount: str, qty: str, money_text: str, qty_text: str) -> None:
    assert format_money(Money(amount, Currency.AZN), en=True) == money_text
    assert format_qty(Decimal(qty), en=True) == qty_text


@pytest.mark.parametrize(
    ("value", "cell"),
    [
        ('=HYPERLINK("x")', '"\'=HYPERLINK(""x"")"'),
        ("+1+1", '"\'+1+1"'),
        ("-2+3", '"\'-2+3"'),
        ("@SUM(A1)", '"\'@SUM(A1)"'),
        ("\tcmd", '"\'\tcmd"'),
        ("\rcmd", '"\'\rcmd"'),
        ("invoice-1.pdf", '"invoice-1.pdf"'),
        ("a=b.pdf", '"a=b.pdf"'),  # only the first character matters
        ('a "b", c', '"a ""b"", c"'),  # quotes doubled, commas stay inside the cell
        (None, '""'),
        (3, '"3"'),
    ],
)
def test_csv_cells_are_quoted_and_never_a_formula(value: object, cell: str) -> None:
    assert csv_cell(value) == cell  # B-40b; the audit CSV uses the same rule
