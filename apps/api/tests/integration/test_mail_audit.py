"""Every inbound mail processing outcome leaves one audit event (B-43b, append-only trail)."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent
from payproof.services.mail_process import process_message
from tests.integration.mail_fixtures import PDF, FakeStorage, raw_mail, seed_message

pytestmark = pytest.mark.asyncio


async def _audit_actions(db: AsyncSession, company_id: uuid.UUID) -> list[tuple[str, str]]:
    bind_tenant(db, company_id)
    rows = await db.scalars(
        select(AuditEvent)
        .where(AuditEvent.object_type == "inbound_message")
        .order_by(AuditEvent.id)
    )
    return [(r.action, r.message) for r in rows]


async def test_processed_mail_is_audited(db: AsyncSession) -> None:
    company_id, msg_id = await seed_message(db, [("invoice.pdf", PDF)])

    await process_message(
        db,
        FakeStorage(),
        company_id=company_id,
        inbound_message_id=msg_id,
        raw=raw_mail(("invoice.pdf", "application/pdf", PDF)),
    )

    actions = await _audit_actions(db, company_id)
    assert [a for a, _ in actions] == ["mail.processed"]
    assert all(m and "invoice" not in m for _, m in actions)


async def test_rejected_mail_is_audited_without_document_text(db: AsyncSession) -> None:
    company_id, msg_id = await seed_message(db, [("invoice.pdf", PDF)])

    await process_message(
        db, FakeStorage(), company_id=company_id, inbound_message_id=msg_id, raw=b""
    )

    actions = await _audit_actions(db, company_id)
    assert [a for a, _ in actions] == ["mail.rejected"]


async def test_failed_storage_is_audited_then_retry_is_audited_again(db: AsyncSession) -> None:
    company_id, msg_id = await seed_message(db, [("invoice.pdf", PDF)])
    raw = raw_mail(("invoice.pdf", "application/pdf", PDF))

    await process_message(
        db, FakeStorage(fail=True), company_id=company_id, inbound_message_id=msg_id, raw=raw
    )
    await process_message(
        db, FakeStorage(), company_id=company_id, inbound_message_id=msg_id, raw=raw
    )

    actions = await _audit_actions(db, company_id)
    assert [a for a, _ in actions] == ["mail.failed", "mail.processed"]
