"""B-40b ③ resume: a worker that died mid-item leaves a PROCESSING claim; once its lease ends the
next run takes it over (at most MAX_ATTEMPTS runs), a live claim is left alone and a follow-up
job comes back for it, and a late run whose claim was taken over writes nothing."""

import datetime as dt

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from payproof.domain.import_batch import CLAIM_LEASE, MAX_ATTEMPTS
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ImportBatch, ImportBatchItem, Job
from payproof.services import import_process
from payproof.worker.imports import import_handler
from payproof.worker.queue import PostgresQueue
from payproof.worker.runner import run_once
from tests.integration.factories import Tenant
from tests.integration.test_import_create import create, items, pdf
from tests.integration.test_import_process import packages, run_batch
from tests.integration.test_upload_service import FakeStorage

JOB = "process_import_batch"


def _ago(delta: dt.timedelta) -> dt.datetime:
    return dt.datetime.now(dt.UTC) - delta


async def _left_by_a_dead_worker(
    db: AsyncSession, a: Tenant, storage: FakeStorage, *, claimed_at: dt.datetime | None,
    attempts: int = 1,
) -> tuple[ImportBatch, ImportBatchItem]:  # fmt: skip
    batch = await create(db, storage, a, ("invoice-1.pdf", pdf(1)))
    [item] = await items(db, batch)
    item.status, item.claimed_at, item.attempts = "PROCESSING", claimed_at, attempts
    await db.commit()
    return batch, item


async def _jobs(db: AsyncSession, status: str) -> list[Job]:
    q = select(Job).where(Job.kind == JOB, Job.status == status)
    return list(await db.scalars(q.execution_options(populate_existing=True)))


async def test_a_claim_past_its_lease_is_taken_over_and_finished_once(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    batch, _ = await _left_by_a_dead_worker(
        db, a, storage, claimed_at=_ago(CLAIM_LEASE + dt.timedelta(minutes=1))
    )
    assert await run_batch(db, storage)
    [item] = await items(db, batch)
    assert (item.status, item.attempts) == ("READY", 2)
    assert await packages(db, a) == 1
    assert await _jobs(db, "QUEUED") == []  # nothing left open: no follow-up


async def test_a_claim_without_a_time_counts_as_expired(db: AsyncSession, a: Tenant) -> None:
    storage = FakeStorage()
    batch, _ = await _left_by_a_dead_worker(db, a, storage, claimed_at=None)  # pre-B-40b row
    assert await run_batch(db, storage)
    assert [(i.status, i.attempts) for i in await items(db, batch)] == [("READY", 2)]


async def test_a_live_claim_is_left_alone_and_a_follow_up_comes_back_for_it(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    claimed = _ago(dt.timedelta(minutes=1))
    batch, _ = await _left_by_a_dead_worker(db, a, storage, claimed_at=claimed)
    assert await run_batch(db, storage)
    [item] = await items(db, batch)
    assert (item.status, item.attempts) == ("PROCESSING", 1)  # another run may still own it
    [follow] = await _jobs(db, "QUEUED")
    assert follow.payload == {"batch_id": str(batch.id)}
    assert follow.run_after == claimed + CLAIM_LEASE  # due exactly when the lease ends
    assert await packages(db, a) == 0


async def test_an_item_out_of_attempts_fails_instead_of_running_again(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    batch, _ = await _left_by_a_dead_worker(db, a, storage, claimed_at=None, attempts=MAX_ATTEMPTS)
    assert await run_batch(db, storage)
    [item] = await items(db, batch)
    assert (item.status, item.reason, item.attempts) == (
        "FAILED", "PROCESSING_ERROR", MAX_ATTEMPTS,
    )  # fmt: skip
    assert await packages(db, a) == 0


async def test_a_late_run_whose_claim_was_taken_over_writes_nothing(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    batch = await create(db, storage, a, ("invoice-2.pdf", pdf(2)))
    [item] = await items(db, batch)
    sessions = async_sessionmaker(
        bind=await db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    async with sessions() as s:
        bind_tenant(s, a.company.id)
        late = await import_process._claim(s, item.id)
    assert late is not None
    item.claimed_at = late + dt.timedelta(seconds=1)  # a newer run took it over meanwhile
    await db.commit()
    async with sessions() as s:
        bind_tenant(s, a.company.id)
        await import_process._work(s, storage, item.id, late)
        await s.commit()
    [item] = await items(db, batch)
    assert (item.status, item.package_id) == ("PROCESSING", None)
    assert await packages(db, a) == 0


async def test_a_crashed_batch_job_resumes_where_it_stopped(db: AsyncSession, a: Tenant) -> None:
    """Two items done, the job died before the third: the next run only does the third."""
    storage = FakeStorage()
    batch = await create(db, storage, a, *[(f"invoice-{n}.pdf", pdf(n)) for n in (11, 12, 13)])
    sessions = async_sessionmaker(
        bind=await db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    for item in (await items(db, batch))[:2]:
        await import_process.process_item(sessions, storage, a.company.id, item.id)
    third = (await items(db, batch))[2]
    third.status, third.claimed_at, third.attempts = "PROCESSING", _ago(CLAIM_LEASE * 2), 1
    await db.commit()
    handlers = {JOB: import_handler(sessions, storage, 1)}
    while await run_once(sessions, PostgresQueue(), handlers):
        pass
    got = [(i.status, i.attempts) for i in await items(db, batch)]
    assert got == [("READY", 1), ("READY", 1), ("READY", 2)]  # done items were not run again
    made = ImportBatchItem.package_id.is_not(None)
    assert await db.scalar(select(func.count()).select_from(ImportBatchItem).where(made)) == 3
