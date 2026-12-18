"""Duplicate / similarity detection for invoice identities (B-35). Pure, deterministic, no AI.

Verdict kinds (most severe wins; every qualifying match is still listed):

| kind                | condition (candidate has the SAME customer_id; others are ignored)     |
|---------------------|------------------------------------------------------------------------|
| exact_conflict      | different package AND (same sha256 OR equal normalised number)         |
| possible_similarity | different package, no exact reason, SAME_PARTIES AND SAME_AMOUNT_AND_DATE |
| new_version         | same package_id, both sha256 known and different, higher version_no    |
| none                | nothing above                                                          |

Precedence: exact_conflict > possible_similarity > new_version > none. The function never
downgrades a hard conflict; dismissing a soft similarity is a caller decision (W-35).

Reasons: SAME_FILE (identical sha256), SAME_NUMBER_AND_CUSTOMER (normalised number equal),
SAME_NUMBER_FORMAT_ONLY (also: raw strings differ), SAME_PARTIES (seller AND buyer VÖEN equal),
SAME_AMOUNT_AND_DATE (total + currency + issued_on equal), SAME_AMOUNT_CURRENCY (total +
currency equal, date differs/missing — supporting only, never enough on its own),
SAME_PACKAGE_NEW_VERSION.

Same package + same sha256 is an idempotent re-upload: no match here (the in-package 409
stays the upload service's job). A missing value on either side never matches on that axis.
Amounts are Decimal quantised to 0.01 and compared only within one currency (AZN != USD).
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from payproof.domain.duplicate_norm import (
    amount_key as _amount,
)
from payproof.domain.duplicate_norm import (
    normalize_currency,
    normalize_number,
    normalize_voen,
)

Kind = Literal["none", "exact_conflict", "possible_similarity", "new_version"]


class Reason(StrEnum):
    SAME_FILE = "SAME_FILE"
    SAME_NUMBER_AND_CUSTOMER = "SAME_NUMBER_AND_CUSTOMER"
    SAME_NUMBER_FORMAT_ONLY = "SAME_NUMBER_FORMAT_ONLY"
    SAME_PARTIES = "SAME_PARTIES"
    SAME_AMOUNT_AND_DATE = "SAME_AMOUNT_AND_DATE"
    SAME_AMOUNT_CURRENCY = "SAME_AMOUNT_CURRENCY"
    SAME_PACKAGE_NEW_VERSION = "SAME_PACKAGE_NEW_VERSION"


_ORDER = {r: i for i, r in enumerate(Reason)}


@dataclass(frozen=True, slots=True)
class Identity:
    """Raw values as extracted/stored; normalisation happens inside classify()."""

    customer_id: uuid.UUID
    seller_voen: str | None
    buyer_voen: str | None
    number: str | None
    issued_on: date | None
    total: Decimal | None
    currency: str | None
    sha256: str | None
    package_id: uuid.UUID | None
    version_no: int | None

    def __post_init__(self) -> None:
        if self.total is not None and not isinstance(self.total, Decimal):
            raise TypeError(f"total must be Decimal, not {type(self.total).__name__}")


@dataclass(frozen=True, slots=True)
class Match:
    package_id: uuid.UUID | None
    version_no: int | None
    reasons: tuple[Reason, ...]


@dataclass(frozen=True, slots=True)
class Verdict:
    kind: Kind
    matches: tuple[Match, ...]


def _eq(a: object, b: object) -> bool:
    return a is not None and b is not None and a == b


def _reasons(new: Identity, old: Identity) -> list[Reason]:
    reasons: list[Reason] = []
    if _eq(new.sha256, old.sha256):
        reasons.append(Reason.SAME_FILE)
    if _eq(normalize_number(new.number), normalize_number(old.number)):
        reasons.append(Reason.SAME_NUMBER_AND_CUSTOMER)
        if new.number != old.number:
            reasons.append(Reason.SAME_NUMBER_FORMAT_ONLY)
    if _eq(normalize_voen(new.seller_voen), normalize_voen(old.seller_voen)) and _eq(
        normalize_voen(new.buyer_voen), normalize_voen(old.buyer_voen)
    ):
        reasons.append(Reason.SAME_PARTIES)
    same_money = _eq(normalize_currency(new.currency), normalize_currency(old.currency)) and _eq(
        _amount(new.total), _amount(old.total)
    )
    if same_money:
        if _eq(new.issued_on, old.issued_on):
            reasons.append(Reason.SAME_AMOUNT_AND_DATE)
        else:
            reasons.append(Reason.SAME_AMOUNT_CURRENCY)
    return reasons


_RANK: dict[Kind, int] = {"exact_conflict": 0, "possible_similarity": 1, "new_version": 2}


def _key(item: tuple[Kind, Match]) -> tuple[int, bool, str, int]:
    kind, m = item
    return (_RANK[kind], m.package_id is None, str(m.package_id), m.version_no or -1)


def classify(new: Identity, existing: Sequence[Identity]) -> Verdict:
    """Classify `new` against the candidates it is given (see module table)."""
    found: list[tuple[Kind, Match]] = []
    for old in existing:
        if old.customer_id != new.customer_id:
            continue  # different customers never match
        if new.package_id is not None and old.package_id == new.package_id:
            is_newer = (
                new.version_no is not None
                and old.version_no is not None
                and new.version_no > old.version_no
            )
            if is_newer and new.sha256 and old.sha256 and new.sha256 != old.sha256:
                match = Match(old.package_id, old.version_no, (Reason.SAME_PACKAGE_NEW_VERSION,))
                found.append(("new_version", match))
            continue
        reasons = _reasons(new, old)
        kind: Kind
        if Reason.SAME_FILE in reasons or Reason.SAME_NUMBER_AND_CUSTOMER in reasons:
            kind = "exact_conflict"
        elif Reason.SAME_PARTIES in reasons and Reason.SAME_AMOUNT_AND_DATE in reasons:
            kind = "possible_similarity"
        else:
            continue
        ordered = tuple(sorted(reasons, key=_ORDER.__getitem__))
        found.append((kind, Match(old.package_id, old.version_no, ordered)))
    if not found:
        return Verdict("none", ())
    found.sort(key=_key)
    return Verdict(found[0][0], tuple(m for _, m in found))
