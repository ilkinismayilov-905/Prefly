"""Decision journal (B-38a): which entries still hold the package back. Pure."""

import datetime as dt

import pytest

from payproof.domain.decisions import (
    DecisionEntry,
    DecisionKind,
    DueDateInPast,
    check_due_date,
    hold,
)
from payproof.domain.enums import PackageStatus
from payproof.domain.status import derive_status

K = DecisionKind


def _e(kind: DecisionKind, version: int) -> DecisionEntry:
    return DecisionEntry(kind=kind, package_version=version)


def test_nothing_decided_holds_nothing() -> None:
    assert hold([], current_version=1) == (False, False)


def test_return_stays_open_across_new_versions_until_resubmitted() -> None:
    # a rule change or a new document bumps the version: the return is still open
    assert hold([_e(K.RETURN_FOR_REVISION, 1)], current_version=3) == (True, False)
    closed = [_e(K.RETURN_FOR_REVISION, 1), _e(K.RESUBMIT, 2)]
    assert hold(closed, current_version=3) == (False, False)
    again = [*closed, _e(K.RETURN_FOR_REVISION, 3)]
    assert hold(again, current_version=3) == (True, False)


def test_reject_holds_only_its_own_version() -> None:
    assert hold([_e(K.REJECT, 2)], current_version=2) == (False, True)
    assert hold([_e(K.REJECT, 2)], current_version=3) == (False, False)


def test_approve_holds_nothing() -> None:
    assert hold([_e(K.APPROVE, 1)], current_version=1) == (False, False)


@pytest.mark.parametrize(("returned", "rejected"), [(True, False), (False, True)])
def test_a_held_package_needs_fix_even_when_every_check_passes(
    returned: bool, rejected: bool
) -> None:
    status = derive_status(
        processing=False, link_confirmed=True, checks=[], approved=False, exported=False,
        returned=returned, rejected=rejected,
    )  # fmt: skip
    assert status is PackageStatus.NEEDS_FIX


def test_processing_still_wins_over_a_hold() -> None:
    status = derive_status(
        processing=True, link_confirmed=True, checks=[], approved=False, exported=False,
        returned=True,
    )  # fmt: skip
    assert status is PackageStatus.PROCESSING


def test_due_date_is_today_or_later() -> None:
    today = dt.date(2026, 12, 19)
    check_due_date(today, today=today)
    check_due_date(dt.date(2027, 1, 5), today=today)
    with pytest.raises(DueDateInPast):
        check_due_date(dt.date(2026, 12, 18), today=today)
