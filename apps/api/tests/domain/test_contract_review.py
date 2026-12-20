from datetime import date

from payproof.domain.contract_review import ReviewItem, route_for_review
from payproof.extraction.contract_clauses import ClauseCandidate

END = date(2026, 12, 31)


def _price(value: str, page: int) -> ClauseCandidate:
    return ClauseCandidate(kind="PRICE", value=value, page=page, quote=f"Price: {value}")


def test_conflicting_prices_are_routed_to_review() -> None:
    items = route_for_review([_price("100.00", 1), _price("250.00", 2)], date(2026, 6, 1), END)
    assert items == [ReviewItem(reason="CONFLICT", kind="PRICE", value="100.00, 250.00")]


def test_same_price_written_two_ways_is_not_a_conflict() -> None:
    items = route_for_review([_price("100", 1), _price("100.00", 2)], date(2026, 6, 1), END)
    assert items == []


def test_reference_after_end_is_expired() -> None:
    items = route_for_review([], date(2027, 1, 1), END)
    assert items == [ReviewItem(reason="EXPIRED", kind=None, value="2026-12-31")]


def test_reference_before_end_is_not_expired() -> None:
    assert route_for_review([], date(2026, 6, 1), END) == []
    assert route_for_review([], date(2026, 6, 1), None) == []


def test_clear_contract_returns_empty() -> None:
    candidates = [_price("100", 1), ClauseCandidate("CURRENCY", "USD", 1, "Currency: USD")]
    assert route_for_review(candidates, date(2026, 6, 1), END) == []
