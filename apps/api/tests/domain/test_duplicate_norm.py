import pytest

from payproof.domain.duplicate_norm import normalize_currency, normalize_number, normalize_voen

# --- normalize_number ---------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("00123", "123"),
        ("000", "0"),
        ("INV-001/2026", "inv1|2026"),
        ("inv 001 / 2026", "inv1|2026"),
        ("INV001/2026", "inv1|2026"),
        ("No. 12", "12"),
        ("№12", "12"),
        ("N 0012", "12"),
        ("no12", "12"),
        ("NOV-12", "nov12"),
        ("N", "n"),
        ("No.", "no"),
        ("A_B#7", "a|b7"),
        ("  Faktura-ə5 ", "faktura|ə5"),
    ],
)
def test_normalize_number(raw: str, expected: str) -> None:
    assert normalize_number(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   ", "-/._#", "№", "№ ."])
def test_normalize_number_empty_is_none(raw: str | None) -> None:
    assert normalize_number(raw) is None


def test_normalize_number_keeps_digit_groups_apart() -> None:
    # "1-22" and "12-2" must never collapse into the same "122"
    assert normalize_number("1-22") != normalize_number("12-2")


def test_normalize_number_keeps_unknown_symbols() -> None:
    assert normalize_number("12+3") != normalize_number("123")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1234567890", "1234567890"),
        (" 1234 567 890 ", "1234567890"),
        ("1234-567-890", "1234567890"),
        ("VÖEN: 1234567890", "1234567890"),
        ("123456789", None),
        ("12345678901", None),
        ("", None),
        (None, None),
    ],
)
def test_normalize_voen(raw: str | None, expected: str | None) -> None:
    assert normalize_voen(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("azn", "AZN"), (" Usd ", "USD"), ("AZ", None), ("AZN1", None), ("₼", None), (None, None)],
)
def test_normalize_currency(raw: str | None, expected: str | None) -> None:
    assert normalize_currency(raw) == expected
