"""B-40b ③ batch TTL: the purge job (queued with the batch) cancels the unstarted items of every
expired batch of the company and deletes the stored import files of its finished items. An item
mid-processing is left alone (a follow-up purge comes back); a live batch is never touched."""

import datetime as dt

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from payproof.domain.import_batch import BATCH_TTL, CLAIM_LEASE
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ImportBatch, Job
from payproof.services import import_recovery
from payproof.services.import_create import PURGE_JOB
from payproof.services.import_process import process_item
from payproof.worker.import_purge import import_purge_handler
from payproof.worker.queue import PostgresQueue
from payproof.worker.runner import run_once
from tests.integration.factories import Tenant
from tests.integration.test_import_create import create, items, pdf
from tests.integration.test_upload_service import FakeStorage


async def _purge_jobs(db: AsyncSession) -> list[Job]:
    q = select(Job).where(Job.kind == PURGE_JOB).order_by(Job.run_after)
    return list(await db.scalars(q.execution_options(populate_existing=True)))


async def _mixed_batch(db: AsyncSession, a: Tenant, storage: FakeStorage) -> ImportBatch:
    """READY, FAILED (technical), QUEUED, PROCESSING (a live claim), FAILED (refused, no file)."""
    batch = await create(
        db, storage, a, *[(f"invoice-{n}.pdf", pdf(n)) for n in (1, 2, 3, 4)],
        ("run.exe", b"MZ\0\0" + b"\0" * 60),
    )  # fmt: skip
    sessions = async_sessionmaker(
        bind=await db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    ready, flaky, _, running, _ = await items(db, batch)
    lost = storage.objects.pop(flaky.storage_key or "")
    for item in (ready, flaky):
        await process_item(sessions, storage, a.company.id, item.id)
    storage.objects[flaky.storage_key or ""] = lost
    running.status, running.attempts = "PROCESSING", 1
    running.claimed_at = dt.datetime.now(dt.UTC)
    await db.commit()
    return batch


async def test_creation_queues_the_purge_for_when_the_batch_expires(
    db: AsyncSession, a: Tenant
) -> None:
    before = dt.datetime.now(dt.UTC)
    await create(db, FakeStorage(), a, ("invoice-1.pdf", pdf(1)))
    [job] = await _purge_jobs(db)
    assert (job.company_id, job.status, job.payload) == (a.company.id, "QUEUED", {})
    assert before + BATCH_TTL < job.run_after < before + BATCH_TTL + dt.timedelta(hours=1)


async def test_an_expired_batch_is_cancelled_and_purged_once(db: AsyncSession, a: Tenant) -> None:
    storage = FakeStorage()
    batch = await _mixed_batch(db, a, storage)
    live = await create(db, storage, a, ("invoice-5.pdf", pdf(5)))  # not expired
    keys = {i.file_name: i.storage_key for i in await items(db, batch)}
    batch.created_at = dt.datetime.now(dt.UTC) - BATCH_TTL - dt.timedelta(seconds=1)
    for job in await _purge_jobs(db):
        job.run_after = dt.datetime.now(dt.UTC)  # due now
    await db.commit()

    sessions = async_sessionmaker(
        bind=await db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    handlers = {PURGE_JOB: import_purge_handler(storage)}
    while await run_once(sessions, PostgresQueue(), handlers):
        pass
    got = [(i.file_name, i.status, i.storage_key is None) for i in await items(db, batch)]
    assert got == [
        ("invoice-1.pdf", "READY", True),
        ("invoice-2.pdf", "FAILED", True),
        ("invoice-3.pdf", "CANCELLED", True),  # never started: cancelled by the TTL
        ("invoice-4.pdf", "PROCESSING", False),  # mid-transaction: left alone
        ("run.exe", "FAILED", True),
    ]
    gone = {keys[n] for n in ("invoice-1.pdf", "invoice-2.pdf", "invoice-3.pdf")}
    assert gone <= set(storage.deleted) and not gone & set(storage.objects)
    assert keys["invoice-4.pdf"] in storage.objects
    assert [(i.status, i.storage_key is None) for i in await items(db, live)] == [("QUEUED", False)]
    [*_, follow] = await _purge_jobs(db)  # comes back when the claim's lease has ended
    assert follow.status == "QUEUED"
    assert follow.run_after > dt.datetime.now(dt.UTC) + CLAIM_LEASE - dt.timedelta(minutes=1)

    assert await import_recovery.retry_failed(db, batch.id) == 0  # expired: its files are gone
    deleted = len(storage.deleted)
    async with sessions() as s:  # once more: nothing left to purge
        bind_tenant(s, a.company.id)
        assert (await import_purge_handler(storage).run(s, follow))["purged_files"] == 0
    assert len(storage.deleted) == deleted
