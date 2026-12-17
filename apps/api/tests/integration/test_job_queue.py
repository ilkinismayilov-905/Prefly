import asyncio
import datetime as dt
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from payproof.core.errors import ErrorCode
from payproof.repositories.models import Company, Job
from payproof.worker.queue import BACKOFF, STALE, PostgresQueue
from tests.integration.factories import Tenant

queue = PostgresQueue()


async def test_claim_order_and_retry_with_backoff(db: AsyncSession, a: Tenant) -> None:
    first = await queue.enqueue(db, company_id=a.company.id, kind="extract_document", payload={})
    later = await queue.enqueue(db, company_id=a.company.id, kind="extract_document", payload={})
    later.run_after = dt.datetime.now(dt.UTC) + dt.timedelta(hours=1)  # not due yet
    job = await queue.claim(db)
    assert job is first and (job.status, job.attempts) == ("RUNNING", 1)
    assert await queue.claim(db) is None  # RUNNING and not-yet-due jobs are not handed out

    before = dt.datetime.now(dt.UTC)
    assert await queue.fail(db, job, ErrorCode.INTERNAL_ERROR) is False
    assert job.status == "QUEUED" and job.run_after >= before + BACKOFF
    for attempt in (2, 3):
        job.run_after = before  # due now
        assert await queue.claim(db) is job and job.attempts == attempt
        final = await queue.fail(db, job, ErrorCode.INTERNAL_ERROR)
    assert final and (job.status, job.error_code) == ("FAILED", "INTERNAL_ERROR")
    assert job.result is None  # a failed job never carries a business result


async def test_job_of_a_dead_worker_is_claimed_again(db: AsyncSession, a: Tenant) -> None:
    job = await queue.enqueue(db, company_id=a.company.id, kind="extract_document", payload={})
    assert await queue.claim(db) is job
    job.locked_at = dt.datetime.now(dt.UTC) - dt.timedelta(hours=1)
    assert await queue.claim(db) is job and job.attempts == 2


async def test_backoff_doubles_with_each_attempt(db: AsyncSession, a: Tenant) -> None:
    job = await queue.enqueue(db, company_id=a.company.id, kind="extract_document", payload={})
    for attempt in (1, 2):
        job.run_after = dt.datetime.now(dt.UTC)
        assert await queue.claim(db) is job and job.attempts == attempt
        before = dt.datetime.now(dt.UTC)
        assert await queue.fail(db, job, ErrorCode.INTERNAL_ERROR) is False
        wait = BACKOFF * 2 ** (attempt - 1)  # 5 s, then 10 s
        assert before + wait <= job.run_after <= dt.datetime.now(dt.UTC) + wait


async def test_permanent_error_fails_at_once(db: AsyncSession, a: Tenant) -> None:
    job = await queue.enqueue(db, company_id=a.company.id, kind="extract_document", payload={})
    assert await queue.claim(db) is job
    assert await queue.fail(db, job, ErrorCode.UNSUPPORTED_FILE_TYPE, retry=False) is True
    assert (job.status, job.attempts, job.error_code) == ("FAILED", 1, "UNSUPPORTED_FILE_TYPE")
    assert job.locked_at is None and await queue.claim(db) is None


async def test_dead_worker_on_the_last_attempt_ends_failed(db: AsyncSession, a: Tenant) -> None:
    """The attempt cap holds for stale reclaims too: no 4th run, no CHECK violation."""
    job = await queue.enqueue(db, company_id=a.company.id, kind="extract_document", payload={})
    job.status, job.attempts = "RUNNING", job.max_attempts
    job.locked_at = dt.datetime.now(dt.UTC) - STALE * 2
    assert await queue.claim(db) is job
    assert (job.status, job.attempts, job.error_code) == ("FAILED", 3, "INTERNAL_ERROR")
    assert job.locked_at is None and await queue.claim(db) is None


@pytest.fixture
async def committed_jobs(db_engine: AsyncEngine) -> AsyncIterator[list[Job]]:
    """Real commits: SKIP LOCKED only matters between two transactions."""
    async with AsyncSession(db_engine, expire_on_commit=False) as s:
        company = Company(name="Queue Test MMC", voen="9900000001")
        s.add(company)
        await s.flush()
        jobs = [Job(company_id=company.id, kind="extract_document", payload={}) for _ in range(2)]
        s.add_all(jobs)
        await s.commit()
    yield jobs
    async with AsyncSession(db_engine) as s:
        await s.execute(delete(Job).where(Job.company_id == company.id))
        await s.execute(delete(Company).where(Company.id == company.id))
        await s.commit()


async def test_two_workers_never_take_the_same_job(
    db_engine: AsyncEngine, committed_jobs: list[Job]
) -> None:
    async with AsyncSession(db_engine) as w1, AsyncSession(db_engine) as w2:
        j1, j2 = await asyncio.gather(queue.claim(w1), queue.claim(w2))
        third = await queue.claim(w1)  # both rows are taken
        assert j1 is not None and j2 is not None and j1.id != j2.id
        assert {j1.id, j2.id} == {j.id for j in committed_jobs} and third is None
        await w1.rollback()
        await w2.rollback()
