"""Deterministic contract clause review routing: conflicting clause values and an expired
contract go to a human. Unreadable clauses need the source document, so they are not here."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal

from payproof.extraction.contract_clauses import ClauseCandidate, ClauseKind

ReviewReason = Literal["CONFLICT", "EXPIRED"]


@dataclass(frozen=True)
class ReviewItem:
    reason: ReviewReason
    kind: ClauseKind | None
    value: str


def _same_value(kind: ClauseKind, a: str, b: str) -> bool:
    if kind == "PRICE":  # "100" and "100.00" are one price; never compared as float
        try:
            return Decimal(a) == Decimal(b)
        except InvalidOperation:
            return a == b
    return a == b


def route_for_review(
    candidates: list[ClauseCandidate], reference: date, effective_to: date | None
) -> list[ReviewItem]:
    items: list[ReviewItem] = []
    by_kind: dict[ClauseKind, list[str]] = {}
    for c in candidates:
        values = by_kind.setdefault(c.kind, [])
        if not any(_same_value(c.kind, c.value, seen) for seen in values):
            values.append(c.value)
    for kind, values in by_kind.items():
        if len(values) > 1:
            items.append(ReviewItem(reason="CONFLICT", kind=kind, value=", ".join(values)))
    if effective_to is not None and reference > effective_to:
        items.append(ReviewItem(reason="EXPIRED", kind=None, value=effective_to.isoformat()))
    return items
