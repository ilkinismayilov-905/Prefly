import asyncio
import datetime as dt
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, async_sessionmaker

from payproof.core.errors import UnsupportedFileType
from payproof.core.settings import get_settings
from payproof.domain.enums import DocumentStatus
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent, Job
from payproof.worker.create import create_handler
from payproof.worker.extract import extract_handler
from payproof.worker.queue import STALE, PostgresQueue
from payproof.worker.runner import Handler, run_once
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


def _sessions(conn: AsyncConnection) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False
    )


def _recording(run: Callable[[], Awaitable[None]]) -> tuple[Handler, list[str]]:
    calls: list[str] = []

    async def go(_: AsyncSession, __: Job) -> dict[str, Any]:
        calls.append("run")
        await run()
        return {}

    async def failed(_: AsyncSession, __: Job) -> None:
        calls.append("failed")

    return Handler(go, failed), calls


async def test_hung_handler_is_cut_off_and_retried(db: AsyncSession, a: Tenant) -> None:
    handler, _ = _recording(lambda: asyncio.sleep(30))
    job = await queue.enqueue(db, company_id=a.company.id, kind="extract_document", payload={})
    await db.commit()
    async with asyncio.timeout(5):  # the job's own timeout fires long before
        assert await run_once(_sessions(await db.connection()), queue, {job.kind: handler}, 0.05)
    await db.refresh(job)
    assert (job.status, job.attempts, job.locked_at) == ("QUEUED", 1, None)  # not stuck RUNNING
    assert dt.timedelta(seconds=get_settings().job_timeout_s) < STALE  # reclaim = dead worker


async def test_permanent_error_fails_without_retry(db: AsyncSession, a: Tenant) -> None:
    async def unsupported() -> None:
        raise UnsupportedFileType

    handler, calls = _recording(unsupported)
    job = await queue.enqueue(db, company_id=a.company.id, kind="extract_document", payload={})
    await db.commit()
    assert await run_once(_sessions(await db.connection()), queue, {job.kind: handler})
    await db.refresh(job)
    assert (job.status, job.attempts, job.error_code) == ("FAILED", 1, "UNSUPPORTED_FILE_TYPE")
    assert calls == ["run", "failed"]


async def test_database_error_in_a_handler_is_retried_not_fatal(
    db: AsyncSession, a: Tenant
) -> None:
    async def bad_write(s: AsyncSession, job: Job) -> dict[str, Any]:
        s.add(Job(company_id=job.company_id, kind="unknown", payload={}))  # CHECK violation
        await s.flush()
        return {}

    handler, _ = _recording(lambda: asyncio.sleep(0))
    job = await queue.enqueue(db, company_id=a.company.id, kind="extract_document", payload={})
    await db.commit()
    handlers = {job.kind: Handler(bad_write, handler.failed)}
    assert await run_once(_sessions(await db.connection()), queue, handlers)
    await db.refresh(job)
    assert (job.status, job.attempts, job.locked_at) == ("QUEUED", 1, None)


async def test_dead_worker_on_last_attempt_runs_only_the_failure_hook(
    db: AsyncSession, a: Tenant
) -> None:
    handler, calls = _recording(lambda: asyncio.sleep(0))
    job = await queue.enqueue(db, company_id=a.company.id, kind="extract_document", payload={})
    job.status, job.attempts = "RUNNING", job.max_attempts
    job.locked_at = dt.datetime.now(dt.UTC) - STALE * 2
    await db.commit()
    assert await run_once(_sessions(await db.connection()), queue, {job.kind: handler})
    await db.refresh(job)
    assert (job.status, job.attempts, calls) == ("FAILED", 3, ["failed"])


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
