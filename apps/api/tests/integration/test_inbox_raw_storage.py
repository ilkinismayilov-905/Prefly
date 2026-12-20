"""Raw inbound MIME is stored at receive time for later processing (B-43b part b)."""

import datetime as dt

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.inbox import sign
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import InboxAlias, InboxMessage
from payproof.services.inbox import (
    InboundAttachmentInput,
    InboundEvent,
    ReceiveResult,
    receive_event,
)
from tests.integration.factories import Tenant, add, make_tenant
from tests.integration.mail_fixtures import FakeStorage, raw_mail

pytestmark = pytest.mark.asyncio

SECRET = b"test-secret-not-real"
NOW = 1_800_000_000
BODY = b'{"event":"evt_raw"}'
RECEIVED_AT = dt.datetime(2026, 12, 20, 9, 0, tzinfo=dt.UTC)


def _event(event_id: str = "evt-raw-1") -> InboundEvent:
    att = InboundAttachmentInput(
        sha256="e" * 64, filename="invoice.pdf", content_type="application/pdf", size_bytes=4
    )
    return InboundEvent(
        provider_event_id=event_id,
        message_id="<raw1@example.test>",
        sender=None,
        received_at=RECEIVED_AT,
        attachments=[att],
    )


async def _alias(db: AsyncSession) -> Tenant:
    t = await make_tenant(db)
    await add(db, InboxAlias(company_id=t.company.id, alias="abcdefghjkmn"))
    return t


async def _receive(
    db: AsyncSession, storage: FakeStorage, event: InboundEvent, raw: bytes
) -> ReceiveResult:
    return await receive_event(
        db,
        provider="fake",
        secret=SECRET,
        signature_hex=sign(SECRET, NOW, BODY),
        timestamp=NOW,
        raw_body=BODY,
        alias="abcdefghjkmn",
        event=event,
        now=NOW,
        raw_mail=raw,
        storage=storage,
    )


async def test_raw_mail_is_stored_and_its_key_recorded(db: AsyncSession) -> None:
    t = await _alias(db)
    storage = FakeStorage()
    raw = raw_mail(("invoice.pdf", "application/pdf", b"%PDF-1.4"))

    result = await _receive(db, storage, _event(), raw)

    bind_tenant(db, t.company.id)
    msg = await db.scalar(select(InboxMessage).where(InboxMessage.id == result.inbound_message_id))
    assert msg is not None
    assert msg.raw_key == f"inbound-raw/{t.company.id}/{msg.id}.eml"
    assert storage.objects[msg.raw_key] == raw


async def test_replay_does_not_store_raw_twice(db: AsyncSession) -> None:
    await _alias(db)
    storage = FakeStorage()
    raw = raw_mail(("invoice.pdf", "application/pdf", b"%PDF-1.4"))
    await _receive(db, storage, _event(), raw)

    again = await _receive(db, storage, _event(), raw)

    assert again.status == "DUPLICATE"
    assert storage.puts == 1


async def test_storage_failure_persists_nothing(db: AsyncSession) -> None:
    t = await _alias(db)
    storage = FakeStorage(fail=True)

    with pytest.raises(OSError):
        await _receive(db, storage, _event(), raw_mail(("invoice.pdf", "application/pdf", b"x")))

    bind_tenant(db, t.company.id)
    count = await db.scalar(select(InboxMessage.id).where(InboxMessage.company_id == t.company.id))
    assert count is None
