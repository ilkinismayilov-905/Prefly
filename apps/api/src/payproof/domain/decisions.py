"""Decision journal (B-38a). Pure: no I/O.

An approver decides one package version under one rule set: APPROVE, RETURN_FOR_REVISION or
REJECT — at most one per version. RESUBMIT is the operator's answer to a return. Entries are
never edited or deleted: a new version keeps the earlier ones as history.

- An open return (no RESUBMIT after it) keeps the package in NEEDS_FIX across new versions:
  automatic re-validation (a rule change also bumps the version) never closes it.
- A REJECT blocks approval and export of exactly the version it was made on.
"""

import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

MIN_REASON = 5  # same as a field correction (B-18)


class DecisionKind(StrEnum):
    APPROVE = "APPROVE"
    RETURN_FOR_REVISION = "RETURN_FOR_REVISION"
    REJECT = "REJECT"
    RESUBMIT = "RESUBMIT"  # not a decision: the operator hands a returned package back


DECISIONS = (DecisionKind.APPROVE, DecisionKind.RETURN_FOR_REVISION, DecisionKind.REJECT)


@dataclass(frozen=True)
class DecisionEntry:
    kind: DecisionKind
    package_version: int


def hold(entries: Iterable[DecisionEntry], *, current_version: int) -> tuple[bool, bool]:
    """(returned, rejected) for the package's journal in time order."""
    returned = rejected = False
    for e in entries:
        if e.kind is DecisionKind.RETURN_FOR_REVISION:
            returned = True
        elif e.kind is DecisionKind.RESUBMIT:
            returned = False
        elif e.kind is DecisionKind.REJECT and e.package_version == current_version:
            rejected = True
    return returned, rejected


class DueDateInPast(ValueError):
    pass


def check_due_date(due: dt.date, *, today: dt.date) -> None:
    if due < today:
        raise DueDateInPast(due.isoformat())
