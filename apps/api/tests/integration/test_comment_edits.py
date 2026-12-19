"""Editing and hiding internal comments (B-42): append-only history, one notification per
mention across edits, hide instead of delete — and still never a change to the package."""

from typing import Any

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Forbidden, InvalidInput
from payproof.domain.enums import Role
from payproof.repositories.models import AuditEvent, CommentRevision
from payproof.seed.fixtures import uid
from payproof.services import comments as svc
from payproof.services.comment_edits import edit_comment, hide_comment
from tests.integration.test_comments_service import (  # noqa: F401 — `demo` is a fixture
    PKG,
    WHOLE,
    demo,
    mentioned,
    snapshot,
)


async def test_edit_and_hide_never_touch_the_package(
    db: AsyncSession,
    demo: list[dict[str, Any]],  # noqa: F811
) -> None:
    before = await snapshot(db)
    c = await svc.create_comment(db, actor_id=uid("u1"), package_id=PKG, body="a", target=WHOLE)
    await edit_comment(db, actor_id=uid("u1"), comment_id=c.id, body="b", mentions=[uid("u2")])
    await hide_comment(
        db, actor_id=uid("u2"), role=Role.APPROVER, comment_id=c.id, reason="Səhv paketdir"
    )
    assert await snapshot(db) == before
    q = select(AuditEvent.action).where(AuditEvent.action.like("comment.%"))
    assert list(await db.scalars(q)) == ["comment.created", "comment.edited", "comment.hidden"]
    assert [p["type"] for p in demo].count("comment.changed") == 3


async def test_one_mention_one_notification_across_edits(
    db: AsyncSession,
    demo: list[dict[str, Any]],  # noqa: F811
) -> None:
    u2, u5 = uid("u2"), uid("u5")
    c = await svc.create_comment(
        db, actor_id=uid("u1"), package_id=PKG, body="Baxın", target=WHOLE, mentions=[u2]
    )
    for body, who in [("Baxın!", [u2]), ("Baxın!!", [u2, u5]), ("Baxın", []), ("Baxın", [u2])]:
        await edit_comment(db, actor_id=uid("u1"), comment_id=c.id, body=body, mentions=who)
    assert await mentioned(db) == sorted([u2, u5])  # an un-mention and re-mention adds none
    created = [p for p in demo if p["type"] == "notification.created"]
    assert len(created) == len({p["event_id"] for p in created}) == 2
    q = select(CommentRevision.old_body).order_by(CommentRevision.created_at)
    assert list(await db.scalars(q)) == ["Baxın", "Baxın!", "Baxın!!"]  # text changes only
    with pytest.raises(DBAPIError):  # append-only
        async with db.begin_nested():
            await db.execute(update(CommentRevision).values(old_body="x"))


async def test_who_may_edit_and_hide(
    db: AsyncSession,
    demo: list[dict[str, Any]],  # noqa: F811
) -> None:
    c = await svc.create_comment(db, actor_id=uid("u1"), package_id=PKG, body="x", target=WHOLE)
    with pytest.raises(Forbidden):  # only the author edits
        await edit_comment(db, actor_id=uid("u2"), comment_id=c.id, body="y", mentions=None)
    with pytest.raises(Forbidden):  # the auditor never hides
        await hide_comment(
            db, actor_id=uid("u5"), role=Role.READONLY, comment_id=c.id, reason="Lazım deyil"
        )
    with pytest.raises(InvalidInput):  # a reason of five characters at least
        await hide_comment(db, actor_id=uid("u1"), role=Role.OPERATOR, comment_id=c.id, reason="x")
    await hide_comment(
        db, actor_id=uid("u1"), role=Role.OPERATOR, comment_id=c.id, reason="Öz səhvim"
    )
    again = await hide_comment(
        db, actor_id=uid("u2"), role=Role.APPROVER, comment_id=c.id, reason="Təkrar gizlət"
    )
    assert (again.hidden_by, again.hidden_reason) == (uid("u1"), "Öz səhvim")  # idempotent
    with pytest.raises(InvalidInput):  # a hidden comment is not edited
        await edit_comment(db, actor_id=uid("u1"), comment_id=c.id, body="y", mentions=None)
    hidden = select(func.count()).where(AuditEvent.action == "comment.hidden")
    assert await db.scalar(hidden) == 1
