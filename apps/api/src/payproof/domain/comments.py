"""Internal comments (B-42): pure rules. A comment never changes a field, a status or a version;
its text stays inside the company (never in an export, a log or an audit message)."""

import uuid
from collections.abc import Iterable
from enum import StrEnum

from payproof.domain.enums import Role
from payproof.domain.permissions import Permission, can

MAX_BODY = 4000
MIN_REASON = 5
MAX_MENTIONS = 20


class CommentTarget(StrEnum):
    """Mirror of `CommentTargetType` in openapi.yaml."""

    PACKAGE = "PACKAGE"
    VERSION = "VERSION"  # one package version
    ISSUE = "ISSUE"  # a rule result and/or an extracted field
    TASK = "TASK"


class InvalidComment(ValueError):
    def __init__(self, field: str) -> None:
        super().__init__(field)
        self.field = field


def clean_body(text: str) -> str:
    body = text.strip()
    if not body or len(body) > MAX_BODY:
        raise InvalidComment("body")
    return body


def clean_reason(text: str) -> str:
    reason = text.strip()
    if len(reason) < MIN_REASON:
        raise InvalidComment("reason")
    return reason


def may_hide(role: Role, *, actor: uuid.UUID, author: uuid.UUID) -> bool:
    """The author hides their own comment; a moderator hides anyone's. Never a reader."""
    if can(role, Permission.MODERATE_COMMENTS):
        return True
    return can(role, Permission.COMMENT) and actor == author


def shown(role: Role, *, hidden: bool) -> bool:
    """May this reader see the text (and mentions) of the comment?"""
    return not hidden or can(role, Permission.MODERATE_COMMENTS)


def new_mentions(
    mentioned: Iterable[uuid.UUID], *, author: uuid.UUID, earlier: set[uuid.UUID]
) -> list[uuid.UUID]:
    """Who gets a notification: once per person per comment, never the author."""
    return [u for u in dict.fromkeys(mentioned) if u != author and u not in earlier]
