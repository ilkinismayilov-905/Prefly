import datetime as dt
import uuid

from sqlalchemy import ARRAY, CheckConstraint, DateTime, Index, Integer, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from payproof.domain.comments import MAX_BODY, MIN_REASON, CommentTarget
from payproof.repositories.models.validation import RULE_ID_CHECK
from payproof.repositories.orm import (
    Base,
    TenantEntity,
    member_fk,
    one_of,
    same_tenant_fk,
    tenant_key,
)

_ISSUE = "target_type = 'ISSUE'"


class Comment(TenantEntity, Base):
    """Internal comment (B-42). Never deleted — hidden with a reason; edits keep the old text in
    `comment_revisions`. Never part of an export; never changes the package it is about."""

    __tablename__ = "comments"
    __table_args__ = (
        tenant_key(),  # replies and notifications point here within the same company
        same_tenant_fk("package_id", "invoice_packages"),
        same_tenant_fk("parent_id", "comments"),
        same_tenant_fk("task_id", "resolution_tasks"),
        member_fk("author_id"),
        member_fk("hidden_by"),
        one_of("target_type", CommentTarget, "target_type_known"),
        CheckConstraint("package_version >= 1", name="package_version_positive"),
        CheckConstraint(f"length(body) BETWEEN 1 AND {MAX_BODY}", name="body_length"),
        CheckConstraint(RULE_ID_CHECK, name="rule_id_format"),
        CheckConstraint("(target_type = 'TASK') = (task_id IS NOT NULL)", name="task_target"),
        CheckConstraint(
            f"({_ISSUE}) = (rule_id IS NOT NULL OR field_path IS NOT NULL)", name="issue_target"
        ),
        CheckConstraint(
            "(hidden_at IS NULL) = (hidden_by IS NULL)"
            f" AND (hidden_at IS NULL OR length(coalesce(hidden_reason, '')) >= {MIN_REASON})",
            name="hidden_complete",
        ),
        Index("ix_comments_package_id_created_at", "package_id", "created_at"),
    )

    package_id: Mapped[uuid.UUID] = mapped_column()
    package_version: Mapped[int] = mapped_column(Integer)
    target_type: Mapped[str] = mapped_column(Text)
    rule_id: Mapped[str | None] = mapped_column(Text)
    field_path: Mapped[str | None] = mapped_column(Text)
    task_id: Mapped[uuid.UUID | None] = mapped_column()
    parent_id: Mapped[uuid.UUID | None] = mapped_column()
    author_id: Mapped[uuid.UUID] = mapped_column()
    body: Mapped[str] = mapped_column(Text)
    mention_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(Uuid), server_default=text("'{}'::uuid[]")
    )
    edited_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    hidden_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    hidden_by: Mapped[uuid.UUID | None] = mapped_column()
    hidden_reason: Mapped[str | None] = mapped_column(Text)


class CommentRevision(TenantEntity, Base):
    """Append-only (a trigger rejects UPDATE and DELETE): the text a comment had before an edit."""

    __tablename__ = "comment_revisions"
    __table_args__ = (
        same_tenant_fk("comment_id", "comments"),
        member_fk("editor_id"),
        Index("ix_comment_revisions_comment_id", "comment_id"),
    )

    comment_id: Mapped[uuid.UUID] = mapped_column()
    editor_id: Mapped[uuid.UUID] = mapped_column()
    old_body: Mapped[str] = mapped_column(Text)
