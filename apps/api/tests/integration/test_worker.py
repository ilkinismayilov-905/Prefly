import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, async_sessionmaker

from payproof.domain.enums import DocumentStatus
from payproof.extraction.mock import MockExtractionAdapter
from payproof.extraction.pipeline import adapter_extractor
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    AuditEvent,
    DocumentVersion,
    EvidenceRef,
    ExtractedField,
    InvoicePackage,
    Job,
    Notification,
)
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.seed.packages import version_id
from payproof.services.upload import Upload, upload
from payproof.worker.extract import extract_handler
from payproof.worker.queue import PostgresQueue
from payproof.worker.runner import run_once
from tests.integration.test_upload_service import PDF, FakeStorage

queue = PostgresQueue()
VERSION = version_id("pkg_1042", "invoice", 1)


@pytest.fixture
async def sessions(db: AsyncSession) -> async_sessionmaker[AsyncSession]:
    """The worker's own sessions, inside the test transaction (commit = savepoint)."""
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    version = await db.get_one(DocumentVersion, VERSION)
    version.status = DocumentStatus.UPLOADED
    await queue.enqueue(
        db,
        company_id=COMPANY_ID,
        kind="extract_document",
        payload={"document_version_id": str(VERSION), "package_id": str(uid("pkg_1042"))},
    )
    await db.commit()
    return async_sessionmaker(
        bind=await db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )


async def _status(db: AsyncSession) -> tuple[str, str, str]:
    job = (await db.scalars(select(Job).execution_options(populate_existing=True))).one()
    version = await db.get_one(DocumentVersion, VERSION, populate_existing=True)
    return job.status, version.status, job.error_code or ""


async def test_job_runs_and_reports_its_result(
    db: AsyncSession, sessions: async_sessionmaker[AsyncSession]
) -> None:
    assert await run_once(sessions, queue, {"extract_document": extract_handler()})
    assert await _status(db) == ("SUCCEEDED", "REVIEW_REQUIRED", "")
    job = (await db.scalars(select(Job))).one()
    assert job.result is not None and job.result["document_version_id"] == str(VERSION)
    assert await run_once(sessions, queue, {"extract_document": extract_handler()}) is False


async def _counts(db: AsyncSession) -> list[int | None]:
    tables = (DocumentVersion, ExtractedField, EvidenceRef, AuditEvent, Notification)
    return [await db.scalar(select(func.count()).select_from(t)) for t in tables]


async def _uploaded(db: AsyncSession, storage: FakeStorage, name: str) -> Job:
    """A new invoice version of pkg_1042 (synthetic bytes) and its queued extraction job."""
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    pkg = await db.get_one(InvoicePackage, uid("pkg_1042"))
    out = await upload(
        db, storage, actor_id=uid("u1"), package_id=pkg.id, doc_type="invoice",
        up=Upload(name, PDF + uuid.uuid4().bytes, pkg.version), endpoint="uploadDocument",
        key=uuid.uuid4(),
    )  # fmt: skip
    return await db.get_one(Job, uuid.UUID(str(out.body["job_id"])))


def _worker(db_conn: AsyncConnection) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=db_conn, join_transaction_mode="create_savepoint", expire_on_commit=False
    )


async def test_delivering_the_same_extraction_twice_writes_once(db: AsyncSession) -> None:
    """A second job for an already extracted version (double enqueue, re-delivery) succeeds
    without new versions, fields, evidence, audit rows or notifications."""
    storage, calls = FakeStorage(), []
    job = await _uploaded(db, storage, "INV-1042_v2_PO-381.pdf")
    real = adapter_extractor(MockExtractionAdapter(), storage)

    async def counted(s: AsyncSession, v: DocumentVersion) -> DocumentStatus:
        calls.append(v.id)
        return await real(s, v)

    handlers = {"extract_document": extract_handler(counted)}
    sessions = _worker(await db.connection())
    assert await run_once(sessions, queue, handlers)
    first = await _counts(db)
    again = await queue.enqueue(db, company_id=COMPANY_ID, kind=job.kind, payload=job.payload)
    await db.commit()
    assert await run_once(sessions, queue, handlers)
    await db.refresh(job)
    await db.refresh(again)
    assert (job.status, again.status, again.result) == ("SUCCEEDED", "SUCCEEDED", job.result)
    assert len(calls) == 1 and await _counts(db) == first
