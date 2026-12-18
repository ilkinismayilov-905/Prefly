import datetime as dt
from decimal import Decimal
from typing import Any

import pytest

from payproof.domain.requirements import RuleProposal, problems
from payproof.domain.snapshot import Rules

CURRENT_FROM = dt.date(2026, 10, 1)
REASON = "Müştəri dekabrdan imzalı təhvil aktı tələb edir."


def _proposal(**over: Any) -> RuleProposal:
    fields: dict[str, Any] = {
        "require_po": True,
        "require_delivery": True,
        "require_signature": True,
        "tolerance": Decimal("0.01"),
        "price_tolerance": None,
        "effective_from": dt.date(2026, 12, 1),
    }
    return RuleProposal(**{**fields, **over})


def test_valid_proposal_has_no_problems() -> None:
    assert problems(_proposal(), current_from=CURRENT_FROM, reason=REASON) == {}
    assert problems(_proposal(price_tolerance=Decimal("0.05")), current_from=None) == {}
    # independent switches: a signature without a required delivery is allowed (R-008 → NA)
    assert problems(_proposal(require_delivery=False), current_from=None) == {}
    # the same day as the current version is not "before" it
    assert problems(_proposal(effective_from=CURRENT_FROM), current_from=CURRENT_FROM) == {}


@pytest.mark.parametrize(
    ("over", "field"),
    [
        ({"require_po": None}, "require_po"),
        ({"require_signature": "yes"}, "require_signature"),
        ({"tolerance": Decimal("1.01")}, "tolerance"),
        ({"tolerance": Decimal("-0.01")}, "tolerance"),
        ({"tolerance": Decimal("0.005")}, "tolerance"),  # 2 decimal places at most
        ({"tolerance": Decimal("NaN")}, "tolerance"),
        ({"price_tolerance": Decimal("1.50")}, "price_tolerance"),
        ({"price_tolerance": Decimal("0.123")}, "price_tolerance"),
        ({"effective_from": dt.date(2026, 9, 30)}, "effective_from"),
    ],
)
def test_each_concern_names_its_field(over: dict[str, Any], field: str) -> None:
    found = problems(_proposal(**over), current_from=CURRENT_FROM, reason=REASON)
    assert list(found) == [field]


@pytest.mark.parametrize("reason", ["  qısa    ", " " * 12, "x" * 501])
def test_reason_is_10_to_500_characters_after_trimming(reason: str) -> None:
    assert list(problems(_proposal(), current_from=None, reason=reason)) == ["reason"]


def test_several_problems_are_reported_together() -> None:
    bad = _proposal(tolerance=Decimal("2"), price_tolerance=Decimal("2"))
    assert set(problems(bad, current_from=None)) == {"tolerance", "price_tolerance"}


@pytest.mark.parametrize("price_tolerance", ["-0.01", "1.01"])
def test_rules_price_tolerance_range(price_tolerance: str) -> None:
    with pytest.raises(ValueError, match="price_tolerance"):
        Rules(True, True, True, Decimal("0.01"), Decimal(price_tolerance))
