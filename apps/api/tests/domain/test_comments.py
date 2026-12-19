"""Internal comments (B-42): body rules, who may hide, who reads hidden text, mention dedupe."""

import uuid

import pytest

from payproof.domain.comments import (
    MAX_BODY,
    CommentTarget,
    InvalidComment,
    clean_body,
    clean_reason,
    may_hide,
    new_mentions,
    shown,
)
from payproof.domain.enums import Role
from tests.domain.test_enums import contract_enum

A, B, C = (uuid.UUID(int=i) for i in (1, 2, 3))


def test_target_matches_contract() -> None:
    assert [t.value for t in CommentTarget] == contract_enum("CommentTargetType")


def test_body_is_trimmed_and_bounded() -> None:
    assert clean_body("  Akt imzasızdır \n") == "Akt imzasızdır"
    for bad in ("", "   \n", "x" * (MAX_BODY + 1)):
        with pytest.raises(InvalidComment):
            clean_body(bad)
    assert clean_body("x" * MAX_BODY) == "x" * MAX_BODY


def test_hide_reason_needs_five_characters() -> None:
    assert clean_reason("  Səhv paket ") == "Səhv paket"
    with pytest.raises(InvalidComment):
        clean_reason(" abc ")


@pytest.mark.parametrize(
    ("role", "own", "allowed"),
    [
        (Role.OPERATOR, True, True),  # the author hides their own
        (Role.OPERATOR, False, False),
        (Role.APPROVER, False, True),  # a moderator hides anyone's
        (Role.ADMIN, False, True),
        (Role.READONLY, True, False),  # the auditor never writes, even "their own"
        (Role.ASSIGNEE, True, False),
    ],
)
def test_who_may_hide(role: Role, own: bool, allowed: bool) -> None:
    assert may_hide(role, actor=A, author=A if own else B) is allowed


@pytest.mark.parametrize(
    ("role", "hidden", "visible"),
    [
        (Role.READONLY, False, True),
        (Role.READONLY, True, False),
        (Role.OPERATOR, True, False),  # also the author: hidden is hidden
        (Role.APPROVER, True, True),  # moderators keep seeing what they review
        (Role.ADMIN, True, True),
    ],
)
def test_hidden_text_only_for_moderators(role: Role, hidden: bool, visible: bool) -> None:
    assert shown(role, hidden=hidden) is visible


def test_new_mentions_skip_the_author_repeats_and_earlier_ones() -> None:
    assert new_mentions([B, A, B, C], author=A, earlier={C}) == [B]
    assert new_mentions([], author=A, earlier=set()) == []
