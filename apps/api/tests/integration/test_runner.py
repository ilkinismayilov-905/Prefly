import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from payproof.domain.enums import DocumentStatus
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent
from payproof.worker.create import create_handler
from payproof.worker.extract import extract_handler
from payproof.worker.queue import PostgresQueue
from payproof.worker.runner import run_once
from tests.integration.factories import Tenant, add, make_document, version

queue = PostgresQueue()


async def test_job_without_a_handler_ends_failed(db: AsyncSession, a: Tenant) -> None:
    job = await queue.enqueue(db, company_id=a.company.id, kind="create_package", payload={})
    await db.commit()
    sessions = async_sessionmaker(
        bind=await db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    for _ in range(3):
        assert await run_once(sessions, queue, {})
        await db.refresh(job)
        job.run_after = func.now()  # skip the backoff wait
        await db.commit()
    await db.refresh(job)
    assert (job.status, job.attempts, job.error_code) == ("FAILED", 3, "INTERNAL_ERROR")
    assert await run_once(sessions, queue, {}) is False


@pytest.mark.parametrize("kind", ["extract_document", "create_package"])
async def test_job_never_touches_another_companys_rows(
    db: AsyncSession, a: Tenant, b: Tenant, kind: str
) -> None:
    """A job runs bound to its own company_id: a payload naming B's rows finds nothing (B-31a)."""
    doc = await make_document(db, b)
    theirs = version(doc, b)
    await add(db, theirs)
    bind_tenant(db, b.company.id)  # the test reads as B; the worker binds its own sessions
    payload = {"document_version_id": str(theirs.id), "package_id": str(doc.package_id)}
    job = await queue.enqueue(db, company_id=a.company.id, kind=kind, payload=payload)
    await db.commit()
    sessions = async_sessionmaker(
        bind=await db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    handlers = {"extract_document": extract_handler(), "create_package": create_handler()}
    for _ in range(3):
        assert await run_once(sessions, queue, handlers)
        await db.refresh(job)
        job.run_after = func.now()
        await db.commit()
    await db.refresh(job)
    await db.refresh(theirs)
    assert (job.status, job.error_code) == ("FAILED", "INTERNAL_ERROR")  # not stuck RUNNING
    assert theirs.status == DocumentStatus.UPLOADED
    audit = select(func.count()).where(AuditEvent.company_id == b.company.id)
    assert await db.scalar(audit) == 0
