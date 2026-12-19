from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.i18n import Msg
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Comment, InvoicePackage, Notification
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services import events
from payproof.services.notifications import notify, notify_mentions
from tests.api.test_contract import assert_matches
from tests.integration.factories import add_fails


async def test_one_row_per_person_and_a_live_event_each(
    db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[dict[str, Any]] = []

    async def capture(_: AsyncSession, payload: dict[str, Any]) -> None:
        sent.append(payload)

    monkeypatch.setattr(events, "notify", capture)
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    pkg = await db.get_one(InvoicePackage, uid("pkg_1038"))
    text = Msg("INV-1038 təsdiqinizi gözləyir", "INV-1038 is waiting for your approval")
    rows = await notify(db, pkg, [uid("u2"), uid("u2"), uid("u1")], text)
    assert [n.user_id for n in rows] == [uid("u2"), uid("u1")]
    assert {(n.text, n.text_en) for n in rows} == {(text.az, text.en)}
    assert [p["event_id"] for p in sent] == [str(n.id) for n in rows]
    for p in sent:
        assert_matches("LiveEvent", p)
        assert p["type"] == "notification.created" and p["package_id"] == str(pkg.id)


async def test_a_mention_notifies_once_per_comment_and_person(
    db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """B-42 dedupe key (comment, person, kind): a repeat sends neither a row nor an event."""
    sent: list[dict[str, Any]] = []

    async def capture(_: AsyncSession, payload: dict[str, Any]) -> None:
        sent.append(payload)

    monkeypatch.setattr(events, "notify", capture)
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    pkg = await db.get_one(InvoicePackage, uid("pkg_1038"))
    new = {"package_version": pkg.version, "target_type": "PACKAGE", "author_id": uid("u1")}
    comments = [Comment(company_id=COMPANY_ID, package_id=pkg.id, body="x", **new) for _ in "ab"]
    db.add_all(comments)
    await db.flush()
    text = Msg("Sizi qeyd etdilər", "You were mentioned")
    first = await notify_mentions(db, pkg, comments[0].id, [uid("u2"), uid("u5"), uid("u2")], text)
    again = await notify_mentions(db, pkg, comments[0].id, [uid("u5"), uid("u2")], text)
    other = await notify_mentions(db, pkg, comments[1].id, [uid("u2")], text)
    assert (first, again, other) == ([uid("u2"), uid("u5")], [], [uid("u2")])
    rows = (await db.scalars(select(Notification).where(Notification.kind == "MENTION"))).all()
    assert len(rows) == 3 and len(sent) == 3
    assert {p["event_id"] for p in sent} == {str(n.id) for n in rows}
    duplicate = Notification(
        company_id=COMPANY_ID, user_id=uid("u2"), package_id=pkg.id, kind="MENTION",
        comment_id=comments[0].id, text="x",
    )  # fmt: skip
    await add_fails(db, duplicate)  # the unique index holds also for a parallel writer
