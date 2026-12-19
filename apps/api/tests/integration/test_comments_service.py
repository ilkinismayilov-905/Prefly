"""Writing internal comments (B-42): a comment never touches the package, notifies each mentioned
person once, keeps its text out of the audit trail and stays inside its package and company."""

import uuid
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import InvalidInput, NotFound
from payproof.domain.comments import CommentTarget
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ApprovalRecord, AuditEvent, InvoicePackage, Notification
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services import comments as svc
from payproof.services import events
from payproof.services.package_query import load_states

PKG = uid("pkg_1035")  # APPROVED_READY: an approval that must stay valid
MARKER = "Gizli daxili qeyd 7731"
WHOLE = svc.Target(CommentTarget.PACKAGE)
Snapshot = tuple[int, str, list[tuple[int, bool]]]


@pytest.fixture
async def demo(db: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Seeded demo company, bound; the live events sent, in order."""
    sent: list[dict[str, Any]] = []

    async def capture(_: AsyncSession, payload: dict[str, Any]) -> None:
        sent.append(payload)

    monkeypatch.setattr(events, "notify", capture)
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    return sent


async def snapshot(db: AsyncSession) -> Snapshot:
    """Version, status and every approval's validity — what a comment must never change."""
    pkg = await db.get_one(InvoicePackage, PKG, populate_existing=True)
    [state] = await load_states(db, [PKG])
    q = select(ApprovalRecord.package_version, ApprovalRecord.valid).where(
        ApprovalRecord.package_id == PKG
    )
    rows = (await db.execute(q.execution_options(populate_existing=True))).all()
    return pkg.version, state.status.value, [(v, ok) for v, ok in rows]


async def mentioned(db: AsyncSession) -> list[uuid.UUID]:
    q = select(Notification.user_id).where(Notification.kind == "MENTION")
    return sorted((await db.scalars(q)).all())


async def test_a_comment_never_touches_the_package(
    db: AsyncSession, demo: list[dict[str, Any]]
) -> None:
    before = await snapshot(db)
    c = await svc.create_comment(
        db, actor_id=uid("u1"), package_id=PKG, body=f"  {MARKER} ", target=WHOLE,
        mentions=[uid("u2"), uid("u5"), uid("u2"), uid("u1")],
    )  # fmt: skip
    assert (c.body, c.package_version, c.author_id) == (MARKER, before[0], uid("u1"))
    assert await snapshot(db) == before
    assert await mentioned(db) == sorted([uid("u2"), uid("u5")])  # never the author
    [e] = (await db.scalars(select(AuditEvent).where(AuditEvent.action.like("comment.%")))).all()
    assert (e.action, e.object_id, e.package_version) == ("comment.created", c.id, before[0])
    assert MARKER not in e.message and MARKER not in str(e.detail)
    assert [p["type"] for p in demo].count("comment.changed") == 1
    assert "package.updated" not in [p["type"] for p in demo]


async def test_a_bad_mention_creates_nothing(db: AsyncSession, demo: list[dict[str, Any]]) -> None:
    with pytest.raises(InvalidInput):
        await svc.create_comment(
            db, actor_id=uid("u1"), package_id=PKG, body="x", target=WHOLE,
            mentions=[uid("u2"), uid("u3")],  # u3 is an assignee
        )  # fmt: skip
    assert await mentioned(db) == []
    trail = select(func.count()).where(AuditEvent.action.like("comment.%"))
    assert await db.scalar(trail) == 0


async def test_targets_parents_and_tenant(db: AsyncSession, demo: list[dict[str, Any]]) -> None:
    pkg = await db.get_one(InvoicePackage, PKG)
    for bad in [
        svc.Target(CommentTarget.VERSION, package_version=pkg.version + 1),
        svc.Target(CommentTarget.VERSION),
        svc.Target(CommentTarget.ISSUE),
        svc.Target(CommentTarget.ISSUE, rule_id="R-099"),
        svc.Target(CommentTarget.TASK, task_id=uuid.uuid4()),
    ]:
        with pytest.raises(InvalidInput):
            await svc.create_comment(db, actor_id=uid("u1"), package_id=PKG, body="x", target=bad)
    with pytest.raises(InvalidInput):
        await svc.create_comment(db, actor_id=uid("u1"), package_id=PKG, body=" ", target=WHOLE)
    issue = await svc.create_comment(
        db, actor_id=uid("u1"), package_id=PKG, body="R-005",
        target=svc.Target(CommentTarget.ISSUE, rule_id="R-005", field_path="invoice.total"),
    )  # fmt: skip
    reply = await svc.create_comment(
        db, actor_id=uid("u2"), package_id=PKG, body="Razıyam", target=WHOLE, parent_id=issue.id
    )
    assert (reply.parent_id, reply.target_type, reply.rule_id) == (issue.id, "ISSUE", "R-005")
    assert [c.id for c in await svc.package_comments(db, PKG)] == [issue.id, reply.id]
    with pytest.raises(InvalidInput):  # a parent of another package
        await svc.create_comment(
            db, actor_id=uid("u1"), package_id=uid("pkg_1036"), body="x", target=WHOLE,
            parent_id=issue.id,
        )  # fmt: skip
    with pytest.raises(NotFound):  # unknown, deleted or another company's package
        await svc.create_comment(
            db, actor_id=uid("u1"), package_id=uuid.uuid4(), body="x", target=WHOLE
        )
