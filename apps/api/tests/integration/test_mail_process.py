"""Inbound mail processing (B-43b): clean attachments are stored, unsafe ones quarantined."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.services.mail_process import process_message
from tests.integration.mail_fixtures import (
    EXE,
    PDF,
    FakeStorage,
    attachment_rows,
    raw_mail,
    seed_message,
)

pytestmark = pytest.mark.asyncio


async def test_clean_pdf_is_stored_and_message_is_processed(db: AsyncSession) -> None:
    company_id, msg_id = await seed_message(db, [("invoice.pdf", PDF)])
    storage = FakeStorage()

    status = await process_message(
        db,
        storage,
        company_id=company_id,
        inbound_message_id=msg_id,
        raw=raw_mail(("invoice.pdf", "application/pdf", PDF)),
    )

    assert status == "PROCESSED"
    (att,) = await attachment_rows(db, company_id)
    assert att.scan_status == "CLEAN"
    assert att.storage_key is not None
    assert storage.objects[att.storage_key] == PDF


async def test_executable_is_quarantined_without_bytes(db: AsyncSession) -> None:
    company_id, msg_id = await seed_message(db, [("setup.exe", EXE)])
    storage = FakeStorage()

    status = await process_message(
        db,
        storage,
        company_id=company_id,
        inbound_message_id=msg_id,
        raw=raw_mail(("setup.exe", "application/octet-stream", EXE)),
    )

    assert status == "NEEDS_REVIEW"
    (att,) = await attachment_rows(db, company_id)
    assert att.scan_status == "QUARANTINED"
    assert att.scan_reason is not None
    assert att.storage_key is None
    assert storage.puts == 0


async def test_hash_mismatch_with_receive_metadata_is_quarantined(db: AsyncSession) -> None:
    company_id, msg_id = await seed_message(db, [("invoice.pdf", PDF)])
    tampered = PDF + b"tampered"

    status = await process_message(
        db,
        FakeStorage(),
        company_id=company_id,
        inbound_message_id=msg_id,
        raw=raw_mail(("invoice.pdf", "application/pdf", tampered)),
    )

    assert status == "NEEDS_REVIEW"
    (att,) = await attachment_rows(db, company_id)
    assert att.scan_status == "QUARANTINED"
    assert att.scan_reason == "CORRUPT"
    assert att.storage_key is None
