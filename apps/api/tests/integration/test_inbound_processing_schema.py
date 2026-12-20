"""Inbound mail processing schema (B-43b): statuses, scan outcome and retention invariants."""

import datetime as dt
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import InboundAttachment, InboxAlias, InboxMessage
from tests.integration.factories import add, add_fails, make_tenant

pytestmark = pytest.mark.asyncio

SHA = "c" * 64
NOW = dt.datetime(2026, 12, 20, 9, 0, tzinfo=dt.UTC)
KEEP_UNTIL = NOW + dt.timedelta(days=30)


async def _message(db: AsyncSession, status: str = "RECEIVED") -> tuple[uuid.UUID, uuid.UUID]:
    t = await make_tenant(db)
    alias = InboxAlias(company_id=t.company.id, alias="abcdefghjkmn")
    await add(db, alias)
    msg = InboxMessage(
        company_id=t.company.id,
        alias_id=alias.id,
        provider="fake",
        provider_event_id=f"evt-{uuid.uuid4()}",
        message_id=f"<{uuid.uuid4()}@example.test>",
        attachments_fingerprint=None,
        received_at=NOW,
        status=status,
    )
    await add(db, msg)
    return t.company.id, msg.id


async def test_processing_statuses_are_accepted(db: AsyncSession) -> None:
    t = await make_tenant(db)
    alias = InboxAlias(company_id=t.company.id, alias="abcdefghjkmn")
    await add(db, alias)
    statuses = ("PROCESSING", "PROCESSED", "NEEDS_REVIEW", "REJECTED", "FAILED")
    for i, status in enumerate(statuses):
        await add(
            db,
            InboxMessage(
                company_id=t.company.id,
                alias_id=alias.id,
                provider="fake",
                provider_event_id=f"evt-{i}",
                message_id=f"<{i}@example.test>",
                attachments_fingerprint=None,
                received_at=NOW,
                status=status,
            ),
        )


async def test_unknown_message_status_fails(db: AsyncSession) -> None:
    t = await make_tenant(db)
    alias = InboxAlias(company_id=t.company.id, alias="pqrstuvwxyz2")
    await add(db, alias)
    bad = InboxMessage(
        company_id=t.company.id,
        alias_id=alias.id,
        provider="fake",
        provider_event_id="evt-bad",
        message_id="<bad@example.test>",
        attachments_fingerprint=None,
        received_at=NOW,
        status="PAID",
    )
    await add_fails(db, bad)


async def test_clean_attachment_needs_a_storage_key(db: AsyncSession) -> None:
    company_id, msg_id = await _message(db)
    await add_fails(
        db,
        InboundAttachment(
            company_id=company_id,
            inbound_message_id=msg_id,
            position=0,
            sha256=SHA,
            filename="a.pdf",
            content_type="application/pdf",
            size_bytes=10,
            scan_status="CLEAN",
            scan_reason=None,
            storage_key=None,
            retention_until=KEEP_UNTIL,
        ),
    )


async def test_quarantined_attachment_has_reason_and_no_bytes(db: AsyncSession) -> None:
    company_id, msg_id = await _message(db)
    await add(
        db,
        InboundAttachment(
            company_id=company_id,
            inbound_message_id=msg_id,
            position=0,
            sha256=SHA,
            filename="a.exe",
            content_type="application/octet-stream",
            size_bytes=10,
            scan_status="QUARANTINED",
            scan_reason="EXECUTABLE",
            storage_key=None,
            retention_until=KEEP_UNTIL,
        ),
    )
    await add_fails(
        db,
        InboundAttachment(
            company_id=company_id,
            inbound_message_id=msg_id,
            position=1,
            sha256="d" * 64,
            filename="b.exe",
            content_type="application/octet-stream",
            size_bytes=10,
            scan_status="QUARANTINED",
            scan_reason=None,
            storage_key="inbound/x/b.exe",
            retention_until=KEEP_UNTIL,
        ),
    )


async def test_retention_defaults_to_thirty_days_when_omitted(db: AsyncSession) -> None:
    company_id, msg_id = await _message(db)
    att = InboundAttachment(
        company_id=company_id,
        inbound_message_id=msg_id,
        position=0,
        sha256=SHA,
        filename="a.pdf",
        content_type="application/pdf",
        size_bytes=10,
        scan_status="QUARANTINED",
        scan_reason="CORRUPT",
        storage_key=None,
    )
    await add(db, att)
    await db.refresh(att)

    # the database fills the default; a retention date is never NULL
    assert att.retention_until is not None
    assert att.retention_until > dt.datetime.now(dt.UTC) + dt.timedelta(days=29)
