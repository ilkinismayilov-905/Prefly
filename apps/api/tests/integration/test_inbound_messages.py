"""Integration tests for inbound mail storage constraints (B-43a slice 2b)."""

import datetime as dt
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import InboundAttachment, InboxAlias, InboxMessage
from tests.integration.factories import add, add_fails, make_tenant

pytestmark = pytest.mark.asyncio
SHA = "a" * 64


def _msg(c: uuid.UUID, a: uuid.UUID, e: str, m: str, fp: str | None = None) -> InboxMessage:
    return InboxMessage(
        company_id=c,
        alias_id=a,
        provider="postmark",
        provider_event_id=e,
        message_id=m,
        attachments_fingerprint=fp,
        received_at=dt.datetime(2026, 12, 20, 5, 0, tzinfo=dt.UTC),
    )


def _att(c: uuid.UUID, m: uuid.UUID, p: int = 0, s: str = SHA, sz: int = 128) -> InboundAttachment:
    return InboundAttachment(
        company_id=c,
        inbound_message_id=m,
        position=p,
        sha256=s,
        filename="inv.pdf",
        content_type="application/pdf",
        size_bytes=sz,
    )


async def test_inbound_message_uniqueness(db: AsyncSession) -> None:
    c1, c2 = (await make_tenant(db)).company.id, (await make_tenant(db)).company.id
    a1 = InboxAlias(company_id=c1, alias="abcdefghjkmn")
    a2 = InboxAlias(company_id=c2, alias="pqrstuvwxyz2")
    await add(db, a1, a2)
    await add(db, _msg(c1, a1.id, "e1", "<m1@x>"))
    await add_fails(db, _msg(c1, a1.id, "e1", "<m2@x>"))
    await add(db, _msg(c2, a2.id, "e1", "<m1@x>"))
    await add_fails(db, _msg(c1, a1.id, "e2", "<m1@x>"))
    await add(db, _msg(c1, a1.id, "e3", "<n1@x>"), _msg(c1, a1.id, "e4", "<n2@x>"))
    await add(db, _msg(c1, a1.id, "e5", "<f1@x>", fp=SHA))
    await add_fails(db, _msg(c1, a1.id, "e6", "<f2@x>", fp=SHA))


async def test_inbound_attachment_constraints(db: AsyncSession) -> None:
    c = (await make_tenant(db)).company.id
    a = InboxAlias(company_id=c, alias="23456789abcd")
    await add(db, a)
    m = _msg(c, a.id, "evt-a", "<att@x>")
    await add(db, m)
    await add_fails(db, _att(c, m.id, s="A" * 64))
    await add_fails(db, _att(c, m.id, s="a" * 63))
    await add_fails(db, _att(c, m.id, sz=-1))
    await add(db, _att(c, m.id, p=0))
    await add_fails(db, _att(c, m.id, p=0, s="b" * 64))
