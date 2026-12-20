"""Raw inbound mail retention (B-43b): the stored .eml is deleted after the retention window,
the key is cleared, and a repeat purge changes nothing."""

import datetime as dt
import hashlib
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.inbox import sign
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent, InboxAlias, InboxMessage, Job
from payproof.services.inbox import InboundAttachmentInput, InboundEvent, receive_event
from payproof.services.inbox_retention import purge_raw
from payproof.worker.inbound_purge import INBOUND_RAW_PURGE_JOB, inbound_raw_purge_handler
from tests.integration.factories import add, make_tenant
from tests.integration.mail_fixtures import PDF, FakeStorage, raw_mail

pytestmark = pytest.mark.asyncio

SECRET = b"test-secret-not-real"
NOW = 1_800_000_000
BODY = b'{"event":"evt_purge"}'


async def _received(
    db: AsyncSession, storage: FakeStorage, company_id: uuid.UUID, n: int
) -> uuid.UUID:
    await add(db, InboxAlias(company_id=company_id, alias="abcdefghjkmn"))
    event = InboundEvent(
        provider_event_id=f"evt-purge-{n}",
        message_id=f"<purge{n}@example.test>",
        sender=None,
        received_at=dt.datetime(2026, 12, 20, 9, 0, tzinfo=dt.UTC),
        attachments=[
            InboundAttachmentInput(
                sha256=hashlib.sha256(PDF).hexdigest(),
                filename="invoice.pdf",
                content_type="application/pdf",
                size_bytes=len(PDF),
            )
        ],
    )
    received = await receive_event(
        db,
        provider="fake",
        secret=SECRET,
        signature_hex=sign(SECRET, NOW, BODY),
        timestamp=NOW,
        raw_body=BODY,
        alias="abcdefghjkmn",
        event=event,
        now=NOW,
        raw_mail=raw_mail(
            ("invoice.pdf", "application/pdf", PDF), message_id=f"<purge{n}@example.test>"
        ),
        storage=storage,
    )
    return received.inbound_message_id


async def test_purge_deletes_raw_object_and_clears_key(db: AsyncSession) -> None:
    t = await make_tenant(db)
    storage = FakeStorage()
    msg_id = await _received(db, storage, t.company.id, 1)
    bind_tenant(db, t.company.id)
    msg = await db.scalar(select(InboxMessage).where(InboxMessage.id == msg_id))
    assert msg is not None and msg.raw_key is not None
    key = msg.raw_key

    assert await purge_raw(db, storage, company_id=t.company.id, message_id=msg_id) is True

    assert key not in storage.objects
    await db.refresh(msg)
    assert msg.raw_key is None
    audit = await db.scalar(select(AuditEvent).where(AuditEvent.action == "mail.raw_purged"))
    assert audit is not None and audit.object_id == msg_id


async def test_repeat_purge_is_a_noop(db: AsyncSession) -> None:
    t = await make_tenant(db)
    storage = FakeStorage()
    msg_id = await _received(db, storage, t.company.id, 2)
    bind_tenant(db, t.company.id)
    await purge_raw(db, storage, company_id=t.company.id, message_id=msg_id)

    assert await purge_raw(db, storage, company_id=t.company.id, message_id=msg_id) is False
    assert storage.deletes == 1


async def test_unknown_message_is_a_noop(db: AsyncSession) -> None:
    t = await make_tenant(db)
    storage = FakeStorage()
    bind_tenant(db, t.company.id)
    assert await purge_raw(db, storage, company_id=t.company.id, message_id=uuid.uuid4()) is False
    assert storage.deletes == 0


async def test_worker_job_runs_the_purge(db: AsyncSession) -> None:
    assert INBOUND_RAW_PURGE_JOB == "purge_inbound_raw"
    t = await make_tenant(db)
    storage = FakeStorage()
    msg_id = await _received(db, storage, t.company.id, 3)
    bind_tenant(db, t.company.id)
    job = Job(
        company_id=t.company.id,
        kind=INBOUND_RAW_PURGE_JOB,
        payload={"inbound_message_id": str(msg_id)},
    )
    out = await inbound_raw_purge_handler(storage).run(db, job)
    assert out == {"purged": True}


async def test_receive_queues_purge_after_retention(db: AsyncSession) -> None:
    from payproof.domain.mail import RAW_RETENTION

    t = await make_tenant(db)
    storage = FakeStorage()
    msg_id = await _received(db, storage, t.company.id, 4)
    bind_tenant(db, t.company.id)
    job = await db.scalar(select(Job).where(Job.kind == INBOUND_RAW_PURGE_JOB))
    assert job is not None
    assert job.payload == {"inbound_message_id": str(msg_id)}
    assert job.run_after - dt.datetime.now(dt.UTC) > RAW_RETENTION - dt.timedelta(minutes=5)
