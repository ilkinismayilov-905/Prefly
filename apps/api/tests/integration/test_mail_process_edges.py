"""Inbound mail processing edges (B-43b): rejection, idempotent rerun, storage retry."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.services.mail_process import process_message
from tests.integration.mail_fixtures import (
    PDF,
    FakeStorage,
    attachment_rows,
    message_status,
    raw_mail,
    seed_message,
)

pytestmark = pytest.mark.asyncio


async def test_message_id_mismatch_rejects_the_message(db: AsyncSession) -> None:
    company_id, msg_id = await seed_message(db, [("invoice.pdf", PDF)])

    status = await process_message(
        db,
        FakeStorage(),
        company_id=company_id,
        inbound_message_id=msg_id,
        raw=raw_mail(("invoice.pdf", "application/pdf", PDF), message_id="<other@example.test>"),
    )

    assert status == "REJECTED"
    (att,) = await attachment_rows(db, company_id)
    assert att.scan_status == "PENDING_SCAN"
    assert await message_status(db, company_id, msg_id) == "REJECTED"


async def test_unparseable_mail_is_rejected(db: AsyncSession) -> None:
    company_id, msg_id = await seed_message(db, [("invoice.pdf", PDF)])

    status = await process_message(
        db,
        FakeStorage(),
        company_id=company_id,
        inbound_message_id=msg_id,
        raw=b"",
    )

    assert status == "REJECTED"


async def test_processing_a_final_message_again_changes_nothing(db: AsyncSession) -> None:
    company_id, msg_id = await seed_message(db, [("invoice.pdf", PDF)])
    storage = FakeStorage()
    raw = raw_mail(("invoice.pdf", "application/pdf", PDF))
    await process_message(db, storage, company_id=company_id, inbound_message_id=msg_id, raw=raw)

    again = await process_message(
        db, storage, company_id=company_id, inbound_message_id=msg_id, raw=raw
    )

    assert again == "PROCESSED"
    assert storage.puts == 1


async def test_storage_failure_leaves_retryable_failed_state(db: AsyncSession) -> None:
    company_id, msg_id = await seed_message(db, [("invoice.pdf", PDF)])
    raw = raw_mail(("invoice.pdf", "application/pdf", PDF))

    failed = await process_message(
        db,
        FakeStorage(fail=True),
        company_id=company_id,
        inbound_message_id=msg_id,
        raw=raw,
    )
    assert failed == "FAILED"
    (att,) = await attachment_rows(db, company_id)
    assert att.scan_status == "PENDING_SCAN"

    retried = await process_message(
        db, FakeStorage(), company_id=company_id, inbound_message_id=msg_id, raw=raw
    )
    assert retried == "PROCESSED"
