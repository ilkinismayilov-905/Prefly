"""HTTP shape of internal comments (openapi: Comment, CommentTarget…, B-42)."""

import datetime as dt
import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from payproof.domain.comments import MAX_BODY, MAX_MENTIONS, CommentTarget
from payproof.schemas.auth import UserRef

RULE_ID = r"^R-0(0[1-9]|10)$"


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TargetIn(_In):
    type: CommentTarget
    package_version: int | None = Field(default=None, ge=1)
    rule_id: str | None = Field(default=None, pattern=RULE_ID)
    field_path: str | None = Field(default=None, min_length=1, max_length=200)
    task_id: uuid.UUID | None = None


class CreateComment(_In):
    body: str = Field(min_length=1, max_length=MAX_BODY)
    target: TargetIn
    parent_id: uuid.UUID | None = None
    mention_user_ids: list[uuid.UUID] = Field(default_factory=list, max_length=MAX_MENTIONS)


class EditComment(_In):
    body: str = Field(min_length=1, max_length=MAX_BODY)
    mention_user_ids: list[uuid.UUID] | None = Field(default=None, max_length=MAX_MENTIONS)


class HideComment(_In):
    reason: str = Field(min_length=5, max_length=500)


class TargetRef(BaseModel):
    type: CommentTarget
    rule_id: str | None
    field_path: str | None
    task_id: uuid.UUID | None

    @classmethod
    def of(cls, c: Any) -> "TargetRef":  # a `Comment` row
        return cls(
            type=CommentTarget(c.target_type), rule_id=c.rule_id, field_path=c.field_path,
            task_id=c.task_id,
        )  # fmt: skip


class Comment(BaseModel):
    id: uuid.UUID
    package_id: uuid.UUID
    package_version: int
    target: TargetRef
    parent_id: uuid.UUID | None
    author: UserRef
    body: str | None  # None: hidden, and the reader is no moderator
    mentions: list[UserRef]
    created_at: dt.datetime
    edited_at: dt.datetime | None
    hidden_at: dt.datetime | None
    hidden_by: UserRef | None
    hidden_reason: str | None


class CommentList(BaseModel):
    items: list[Comment]  # oldest first


class CandidateList(BaseModel):
    items: list[UserRef]


class CommentLink(BaseModel):
    """Deep link of a MENTION notification: package, version, issue/task, comment anchor."""

    package_id: uuid.UUID
    package_version: int
    comment_id: uuid.UUID
    anchor: str
    target: TargetRef
