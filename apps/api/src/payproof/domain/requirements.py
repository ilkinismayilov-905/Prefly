"""Validation of a proposed customer rule set (B-34b): one check per concern, each naming its
field, so create and preview refuse the same proposals with the same field errors."""

import datetime as dt
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

_STEP = Decimal("0.01")
REASON_MIN, REASON_MAX = 10, 500


class Needed(StrEnum):
    CUSTOMER = "CUSTOMER"
    RESPONSIBLE = "RESPONSIBLE"
    ORDER = "ORDER"
    DELIVERY_NOTE = "DELIVERY_NOTE"


class Stage(StrEnum):
    CREATE = "CREATE"  # a package cannot be created without it
    APPROVAL = "APPROVAL"  # optional at creation; the customer's rules block approval


@dataclass(frozen=True)
class RuleNeeds:
    require_po: bool
    require_delivery: bool


def missing(
    *, customer: bool, responsible: bool, order: bool, delivery: bool, rules: RuleNeeds | None
) -> list[tuple[Needed, Stage]]:
    """What a proposed package still lacks (B-39b). The invoice is the group itself. `rules`
    None: the customer or its rule set is not known yet, so approval needs are not known."""
    out = [(Needed.CUSTOMER, Stage.CREATE)] if not customer else []
    out += [(Needed.RESPONSIBLE, Stage.CREATE)] if not responsible else []
    if rules and rules.require_po and not order:
        out.append((Needed.ORDER, Stage.APPROVAL))
    if rules and rules.require_delivery and not delivery:
        out.append((Needed.DELIVERY_NOTE, Stage.APPROVAL))
    return out


@dataclass(frozen=True)
class RuleProposal:
    require_po: bool
    require_delivery: bool
    require_signature: bool
    tolerance: Decimal  # R-009 sum tolerance, in the invoice currency
    price_tolerance: Decimal | None  # R-005 relative unit-price tolerance; None = exact match
    effective_from: dt.date


def _ratio_problem(value: object) -> str | None:
    """0.00-1.00 with at most two decimal places."""
    if not isinstance(value, Decimal) or not value.is_finite():
        return "0.00–1.00 aralığında olmalıdır"
    if not Decimal(0) <= value <= Decimal(1):
        return "0.00–1.00 aralığında olmalıdır"
    if value != value.quantize(_STEP):
        return "ən çoxu 2 onluq rəqəm"
    return None


def problems(
    p: RuleProposal, *, current_from: dt.date | None, reason: str | None = None
) -> dict[str, str]:
    """Field -> Azerbaijani message; empty when the proposal is valid. `current_from` is the
    effective date of the current version (None for a first set); `reason` only on create."""
    found: dict[str, str] = {}
    # document requirements: independent switches (prototype); R-008 is NA without a delivery
    for flag in ("require_po", "require_delivery", "require_signature"):
        if not isinstance(getattr(p, flag), bool):
            found[flag] = "true və ya false olmalıdır"
    # sum tolerance (R-009) and price tolerance (R-005), separately
    if problem := _ratio_problem(p.tolerance):
        found["tolerance"] = problem
    if p.price_tolerance is not None and (problem := _ratio_problem(p.price_tolerance)):
        found["price_tolerance"] = problem
    if current_from is not None and p.effective_from < current_from:
        found["effective_from"] = (
            f"cari qayda dəstinin tarixindən ({current_from}) əvvəl ola bilməz"
        )
    if reason is not None and not REASON_MIN <= len(reason.strip()) <= REASON_MAX:
        found["reason"] = f"{REASON_MIN}–{REASON_MAX} simvol olmalıdır"
    return found
