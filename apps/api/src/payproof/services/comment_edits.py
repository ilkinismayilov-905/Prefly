"""Edit and hide an internal comment (B-42). The old text is kept as an append-only revision;
nothing is deleted — a hidden comment keeps its row, its revisions and its audit trail."""

import datetime as dt
import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Forbidden, NotFound
from payproof.core.i18n import Msg
from payproof.domain import comments as rules
from payproof.domain.enums import Role
from payproof.repositories.models import Comment, CommentRevision, InvoicePackage
from payproof.services.comments import audit, clean_body, invalid, live_package
from payproof.services.mentions import mentionable, notify_mentioned

HIDDEN = Msg("Gizlədilmiş şərh dəyişdirilə bilməz.", "A hidden comment cannot be edited.")


async def _locked(session: AsyncSession, comment_id: uuid.UUID) -> tuple[Comment, InvoicePackage]:
    """Row lock: parallel edits and hides of one comment run one after the other."""
    c = await session.scalar(select(Comment).where(Comment.id == comment_id).with_for_update())
    if c is None:
        raise NotFound  # also another company's comment
    return c, await live_package(session, c.package_id)


async def edit_comment(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    comment_id: uuid.UUID,
    body: str,
    mentions: Sequence[uuid.UUID] | None,  # None keeps the mention list
) -> Comment:
    c, pkg = await _locked(session, comment_id)
    if c.author_id != actor_id:
        raise Forbidden
    if c.hidden_at is not None:
        raise invalid("body", HIDDEN, reason="COMMENT_HIDDEN")
    text = clean_body(body)
    wanted = list(c.mention_ids) if mentions is None else await mentionable(session, mentions)
    if text == c.body and wanted == list(c.mention_ids):
        await session.commit()
        return c  # nothing changed: no revision, no audit, no notification
    revision = None
    if text != c.body:
        now = dt.datetime.now(dt.UTC)
        revision = CommentRevision(
            company_id=c.company_id, comment_id=c.id, editor_id=actor_id, old_body=c.body,
            created_at=now,
        )  # fmt: skip
        session.add(revision)
        c.body, c.edited_at = text, now
    c.mention_ids = wanted
    await session.flush()
    notified = await notify_mentioned(session, pkg, c)
    await audit(
        session, actor_id, "comment.edited", c, pkg, "Daxili şərh dəyişdirildi",
        revision_id=str(revision.id) if revision else None,
        mentioned=[str(u) for u in notified],
    )  # fmt: skip
    await session.refresh(c)
    await session.commit()
    return c


async def hide_comment(
    session: AsyncSession, *, actor_id: uuid.UUID, role: Role, comment_id: uuid.UUID, reason: str
) -> Comment:
    c, pkg = await _locked(session, comment_id)
    if not rules.may_hide(role, actor=actor_id, author=c.author_id):
        raise Forbidden
    try:
        why = rules.clean_reason(reason)
    except rules.InvalidComment as e:
        raise invalid(e.field) from None
    if c.hidden_at is not None:
        await session.commit()
        return c  # idempotent: the first hide stands, no second audit event
    c.hidden_at, c.hidden_by, c.hidden_reason = dt.datetime.now(dt.UTC), actor_id, why
    await session.flush()
    await audit(session, actor_id, "comment.hidden", c, pkg, "Daxili şərh gizlədildi")
    await session.refresh(c)
    await session.commit()
    return c
