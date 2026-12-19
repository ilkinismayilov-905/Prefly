"""Internal comments (B-42): write and list. A comment never changes the package — no version
bump, no status, no approval — and its text goes nowhere but `comments` and `comment_revisions`
(never the audit trail, a log, an export or a notification)."""

import datetime as dt
import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import InvalidInput, NotFound
from payproof.core.i18n import Msg, tr
from payproof.domain import comments as rules
from payproof.domain.comments import CommentTarget
from payproof.repositories.models import Comment, InvoicePackage, ResolutionTask
from payproof.services.audit import record
from payproof.services.mentions import mentionable, notify_mentioned

RULE_ID = re.compile(r"^R-0(0[1-9]|10)$")
MAX_PATH = 200
BAD = Msg("Şərh məlumatı yanlışdır.", "The comment data is invalid.")
THREAD = ("target_type", "package_version", "rule_id", "field_path", "task_id")


@dataclass(frozen=True)
class Target:
    type: CommentTarget
    package_version: int | None = None
    rule_id: str | None = None
    field_path: str | None = None
    task_id: uuid.UUID | None = None


def invalid(field: str, message: Msg = BAD, **details: str) -> InvalidInput:
    return InvalidInput(message, {"fields": {field: tr(message)}, **details})


def clean_body(body: str) -> str:
    try:
        return rules.clean_body(body)
    except rules.InvalidComment as e:
        raise invalid(e.field) from None


async def live_package(session: AsyncSession, package_id: uuid.UUID) -> InvoicePackage:
    pkg = await session.scalar(
        select(InvoicePackage).where(
            InvoicePackage.id == package_id, InvoicePackage.deleted_at.is_(None)
        )
    )
    if pkg is None:
        raise NotFound  # also another company's package
    return pkg


async def _target(session: AsyncSession, pkg: InvoicePackage, t: Target) -> dict[str, object]:
    cols: dict[str, object] = {"target_type": t.type.value, "package_version": pkg.version}
    if t.type is CommentTarget.VERSION:
        if t.package_version is None or not 1 <= t.package_version <= pkg.version:
            raise invalid("target.package_version")
        cols["package_version"] = t.package_version
    elif t.type is CommentTarget.ISSUE:
        if t.rule_id is None and not t.field_path:
            raise invalid("target")
        if t.rule_id is not None and not RULE_ID.match(t.rule_id):
            raise invalid("target.rule_id")
        if t.field_path is not None and not 0 < len(t.field_path) <= MAX_PATH:
            raise invalid("target.field_path")
        cols |= {"rule_id": t.rule_id, "field_path": t.field_path or None}
    elif t.type is CommentTarget.TASK:
        task = t.task_id and await session.scalar(
            select(ResolutionTask.id).where(
                ResolutionTask.id == t.task_id,
                ResolutionTask.package_id == pkg.id,
                ResolutionTask.deleted_at.is_(None),
            )
        )
        if not task:
            raise invalid("target.task_id")  # another package's or company's task too
        cols["task_id"] = t.task_id
    return cols


async def audit(
    session: AsyncSession, actor: uuid.UUID, action: str, c: Comment, pkg: InvoicePackage,
    message: str, **detail: object,
) -> None:  # fmt: skip
    """Ids and kinds only — the text stays in the comment (no comment text in the trail)."""
    await record(
        session, actor_id=actor, action=action, message=message, object_type="comment",
        object_id=c.id, package=pkg, detail={"target_type": c.target_type, **detail},
    )  # fmt: skip


async def create_comment(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    package_id: uuid.UUID,
    body: str,
    target: Target,
    parent_id: uuid.UUID | None = None,
    mentions: Sequence[uuid.UUID] = (),
) -> Comment:
    pkg = await live_package(session, package_id)
    text = clean_body(body)
    if parent_id is not None:
        parent = await session.scalar(
            select(Comment).where(Comment.id == parent_id, Comment.package_id == pkg.id)
        )
        if parent is None or parent.hidden_at is not None:
            raise invalid("parent_id")
        cols = {k: getattr(parent, k) for k in THREAD}  # a reply stays in its thread's context
    else:
        cols = await _target(session, pkg, target)
    wanted = await mentionable(session, mentions)
    # wall clock, not the transaction start: replies sort after their parent in one transaction
    now = dt.datetime.now(dt.UTC)
    c = Comment(
        company_id=pkg.company_id, package_id=pkg.id, parent_id=parent_id, author_id=actor_id,
        body=text, mention_ids=wanted, created_at=now, **cols,
    )  # fmt: skip
    session.add(c)
    await session.flush()
    notified = await notify_mentioned(session, pkg, c)
    await audit(
        session, actor_id, "comment.created", c, pkg, "Daxili şərh əlavə edildi",
        parent_id=str(parent_id) if parent_id else None, mentioned=[str(u) for u in notified],
    )  # fmt: skip
    await session.refresh(c)
    await session.commit()
    return c


async def package_comments(session: AsyncSession, package_id: uuid.UUID) -> list[Comment]:
    pkg = await live_package(session, package_id)
    q = select(Comment).where(Comment.package_id == pkg.id)
    return list((await session.scalars(q.order_by(Comment.created_at, Comment.id))).all())
