from decimal import Decimal

import pytest

from payproof.domain.matching import DeliveryLine, MatchCode, Violation, received_by_line


def line(note: str, qty: str, product: str = "P-1", unit: str | None = "ədəd") -> DeliveryLine:
    return DeliveryLine(note_identity=note, product_code=product, unit=unit, qty=Decimal(qty))


def test_several_delivery_notes_add_up_per_line() -> None:
    # Stage 07: 400 + 350 + 250 delivered cover an order of 1 000
    got = received_by_line([line("TS-1", "400"), line("TS-2", "350"), line("TS-3", "250")])
    assert got.by_line == {("P-1", "ədəd"): Decimal("1000")}
    assert got.violations == ()


def test_lines_are_kept_apart_by_product_and_unit() -> None:
    got = received_by_line(
        [line("TS-1", "5"), line("TS-1", "2", product="P-2"), line("TS-2", "3", unit="kq")]
    )
    assert got.by_line == {
        ("P-1", "ədəd"): Decimal("5"),
        ("P-2", "ədəd"): Decimal("2"),
        ("P-1", "kq"): Decimal("3"),  # never converted into pieces
    }


def test_unstated_unit_is_not_merged_with_a_known_unit() -> None:
    got = received_by_line([line("TS-1", "4"), line("TS-2", "6", unit=None)])
    assert got.by_line == {("P-1", "ədəd"): Decimal("4"), ("P-1", None): Decimal("6")}


def test_duplicate_delivery_note_is_counted_once() -> None:
    got = received_by_line([line("TS-1", "400"), line("TS-1", "400"), line("TS-2", "350")])
    assert got.by_line == {("P-1", "ədəd"): Decimal("750")}
    assert got.violations == ()


def test_conflicting_copies_of_one_note_block_and_count_once() -> None:
    got = received_by_line([line("TS-1", "400"), line("TS-1", "450")])
    assert got.by_line == {("P-1", "ədəd"): Decimal("400")}
    assert got.violations == (
        Violation(MatchCode.DUPLICATE_CONFLICT, product_code="P-1", unit="ədəd"),
    )


def test_decimal_precision_is_exact() -> None:
    got = received_by_line([line("TS-1", "0.1"), line("TS-2", "0.2")])
    assert got.by_line == {("P-1", "ədəd"): Decimal("0.3")}


@pytest.mark.parametrize("qty", [0.1, 1, Decimal("NaN")])
def test_quantity_must_be_a_finite_decimal(qty: object) -> None:
    with pytest.raises(TypeError):
        DeliveryLine(note_identity="TS-1", product_code="P-1", unit="ədəd", qty=qty)  # type: ignore[arg-type]
