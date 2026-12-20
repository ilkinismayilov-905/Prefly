"""Worker job `inbound_process` (B-43b part b): reads raw mail back and runs processing."""

import datetime as dt
import hashlib

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.inbox import sign
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import InboxAlias, Job
from payproof.services.inbox import InboundAttachmentInput, InboundEvent, receive_event
from payproof.worker.inbound import INBOUND_PROCESS_JOB, inbound_process_handler
from tests.integration.factories import add, make_tenant
from tests.integration.mail_fixtures import PDF, FakeStorage, attachment_rows, raw_mail

pytestmark = pytest.mark.asyncio

SECRET = b"test-secret-not-real"
NOW = 1_800_000_000
BODY = b'{"event":"evt_job"}'


async def test_job_name_is_stable() -> None:
    assert INBOUND_PROCESS_JOB == "inbound_process"


async def test_job_processes_raw_mail_stored_at_receive(db: AsyncSession) -> None:
    t = await make_tenant(db)
    await add(db, InboxAlias(company_id=t.company.id, alias="abcdefghjkmn"))
    storage = FakeStorage()
    event = InboundEvent(
        provider_event_id="evt-job-1",
        message_id="<m1@example.test>",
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
        raw_mail=raw_mail(("invoice.pdf", "application/pdf", PDF)),
        storage=storage,
    )

    bind_tenant(db, t.company.id)
    job = Job(
        company_id=t.company.id,
        kind=INBOUND_PROCESS_JOB,
        payload={"inbound_message_id": str(received.inbound_message_id)},
    )
    out = await inbound_process_handler(storage).run(db, job)

    assert out == {"status": "PROCESSED"}
    (att,) = await attachment_rows(db, t.company.id)
    assert att.scan_status == "CLEAN"
