import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession, async_sessionmaker

from payproof.domain.enums import DocumentStatus
from payproof.extraction.mock import MockExtractionAdapter
from payproof.extraction.pipeline import adapter_extractor
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    AuditEvent,
    Company,
    DocumentVersion,
    EvidenceRef,
    ExtractedField,
    InvoicePackage,
    Job,
    Notification,
    ValidationRun,
)
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.seed.packages import version_id
from payproof.services.upload import Upload, upload
from payproof.worker.extract import extract_handler
from payproof.worker.queue import PostgresQueue
from payproof.worker.runner import Handler, run_once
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


async def _written_for(db: AsyncSession, v: uuid.UUID) -> list[int | None]:
    """Extraction rows and audit events the worker wrote for one document version."""
    q = [
        select(func.count()).where(ExtractedField.document_version_id == v),
        select(func.count()).where(EvidenceRef.document_version_id == v),
        select(func.count()).where(AuditEvent.object_id == v, AuditEvent.actor_id.is_(None)),
    ]
    return [await db.scalar(s) for s in q]


async def test_job_of_a_replaced_version_writes_nothing(db: AsyncSession) -> None:
    """v3 arrived before v2's job ran: v2's late result must not touch the package."""
    storage, calls = FakeStorage(), []
    job = await _uploaded(db, storage, "INV-1042_v2_PO-381.pdf")
    pkg = await db.get_one(InvoicePackage, uid("pkg_1042"))
    await upload(
        db, storage, actor_id=uid("u1"), package_id=pkg.id, doc_type="invoice",
        up=Upload("INV-1042_v3.pdf", PDF + b"v3", pkg.version), endpoint="uploadDocument",
        key=uuid.uuid4(),
    )  # fmt: skip
    real = adapter_extractor(MockExtractionAdapter(), storage)

    async def counted(s: AsyncSession, v: DocumentVersion) -> DocumentStatus:
        calls.append(v.id)
        return await real(s, v)

    handlers = {"extract_document": extract_handler(counted)}
    assert await run_once(_worker(await db.connection()), queue, handlers)
    await db.refresh(job)
    old = uuid.UUID(job.payload["document_version_id"])
    assert job.status == "SUCCEEDED" and calls == []
    assert (await db.get_one(DocumentVersion, old, populate_existing=True)).status == "UPLOADED"
    assert await _written_for(db, old) == [0, 0, 0]


async def test_version_replaced_during_extraction_keeps_the_current_one(db: AsyncSession) -> None:
    """Checked again at write time, under the package lock that uploads take."""
    storage = FakeStorage()
    job = await _uploaded(db, storage, "INV-1042_v2_PO-381.pdf")
    real = adapter_extractor(MockExtractionAdapter(), storage)

    async def newer_arrives(s: AsyncSession, v: DocumentVersion) -> DocumentStatus:
        s.add(
            DocumentVersion(
                company_id=v.company_id, document_id=v.document_id, version_no=v.version_no + 1,
                file_name="INV-1042_v3.pdf", storage_key=f"{uuid.uuid4()}", sha256="b" * 64,
                mime="application/pdf", size=1, pages=1, source_kind="pdf",
                uploaded_by=uid("u1"), package_version_at_upload=1,
            )
        )  # fmt: skip
        return await real(s, v)

    handlers = {"extract_document": extract_handler(newer_arrives)}
    assert await run_once(_worker(await db.connection()), queue, handlers)
    await db.refresh(job)
    old = uuid.UUID(job.payload["document_version_id"])
    assert job.status == "SUCCEEDED"
    assert (await db.get_one(DocumentVersion, old, populate_existing=True)).status == "UPLOADED"
    assert await _written_for(db, old) == [0, 0, 0]


async def test_worker_that_lost_its_claim_discards_its_work(db_engine: AsyncEngine) -> None:
    """Double delivery: a slow worker resumes after its job was reclaimed — only the new owner
    may write. Real commits: the reclaim happens in another transaction."""
    async with AsyncSession(db_engine, expire_on_commit=False) as s:
        company = Company(name="Fence Test MMC", voen="9900000002")
        s.add(company)
        await s.flush()
        job = Job(company_id=company.id, kind="extract_document", payload={})
        s.add(job)
        await s.commit()

    async def reclaimed_meanwhile(s: AsyncSession, _: Job) -> dict[str, Any]:
        s.add(Company(name="Side Effect MMC", voen="9900000003"))  # the slow worker's write
        async with AsyncSession(db_engine) as other:
            await other.execute(
                update(Job).where(Job.id == job.id).values(locked_at=func.now(), attempts=2)
            )
            await other.commit()
        return {}

    async def never(_: AsyncSession, __: Job) -> None:
        raise AssertionError("the job is the new owner's, not failed")

    try:
        sessions = async_sessionmaker(db_engine, expire_on_commit=False)
        handlers = {"extract_document": Handler(reclaimed_meanwhile, never)}
        assert await run_once(sessions, queue, handlers)
        async with AsyncSession(db_engine) as s:
            fresh = await s.get_one(Job, job.id)
            assert (fresh.status, fresh.attempts, fresh.result) == ("RUNNING", 2, None)
            assert await s.scalar(select(Company.id).where(Company.voen == "9900000003")) is None
    finally:
        async with AsyncSession(db_engine) as s:
            await s.execute(delete(Job).where(Job.company_id == company.id))
            await s.execute(delete(Company).where(Company.voen.in_(["9900000002", "9900000003"])))
            await s.commit()


def _broken() -> Callable[..., Awaitable[DocumentStatus]]:
    async def extract(*_: object) -> DocumentStatus:
        raise RuntimeError("PDF parser crashed on INV-1042 text")  # never logged

    return extract


async def test_failing_job_retries_then_fails_without_a_business_result(
    db: AsyncSession, sessions: async_sessionmaker[AsyncSession], caplog: pytest.LogCaptureFixture
) -> None:
    runs = await db.scalar(select(func.count()).select_from(ValidationRun))
    handlers = {"extract_document": extract_handler(_broken())}
    for attempt in range(3):
        if attempt:  # skip the backoff wait
            (await db.scalars(select(Job))).one().run_after = func.now()
            await db.commit()
        assert await run_once(sessions, queue, handlers)
    assert await _status(db) == ("FAILED", "FAILED", "INTERNAL_ERROR")
    job = (await db.scalars(select(Job))).one()
    assert (job.attempts, job.result) == (3, None)
    assert await db.scalar(select(func.count()).select_from(ValidationRun)) == runs  # no PASS
    failed = await db.scalar(select(AuditEvent).where(AuditEvent.action == "document.failed"))
    assert failed is not None and failed.object_id == VERSION
    assert "INV-1042 text" not in caplog.text and "RuntimeError" in caplog.text
