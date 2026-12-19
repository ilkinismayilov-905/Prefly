"""B-40b ②: retry only technical failures (with their file and attempts left), cancel only items
not started yet. A retry never processes a success again and never makes a second package."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import NotFound
from payproof.domain.import_batch import MAX_ATTEMPTS
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ImportBatch, ImportBatchItem, Job
from payproof.services import import_recovery
from tests.integration.factories import Tenant
from tests.integration.test_import_create import create, items, pdf
from tests.integration.test_import_process import packages, run_batch
from tests.integration.test_upload_service import FakeStorage


async def _batch_jobs(db: AsyncSession, batch: ImportBatch) -> int:
    q = select(func.count()).where(
        Job.kind == "process_import_batch", Job.payload["batch_id"].astext == str(batch.id)
    )
    return await db.scalar(q) or 0


async def _lose(storage: FakeStorage, key: str | None) -> bytes:
    """Storage cannot hand the object out for one run (a technical error); returns it."""
    return storage.objects.pop(key or "")


async def test_only_the_failed_item_is_retried_and_nothing_twice(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    batch = await create(
        db, storage, a, ("invoice-1.pdf", pdf(1)), ("invoice-2.pdf", pdf(2)),
        ("invoice-9.pdf", b"%PDF-1.4\n broken"),
    )  # fmt: skip
    ok, flaky, broken = await items(db, batch)
    data = await _lose(storage, flaky.storage_key)
    assert await run_batch(db, storage)
    got = [(i.status, i.reason, i.attempts) for i in await items(db, batch)]
    assert got == [("READY", None, 1), ("FAILED", "PROCESSING_ERROR", 1), ("FAILED", "CORRUPT", 0)]
    storage.objects[flaky.storage_key or ""] = data  # the storage is back

    assert await import_recovery.retry_failed(db, batch.id) == 1
    ok, flaky, broken = await items(db, batch)
    assert (flaky.status, flaky.reason, flaky.finished_at) == ("QUEUED", None, None)
    assert (ok.status, broken.status) == ("READY", "FAILED")  # a success and a refusal stay
    assert await _batch_jobs(db, batch) == 2  # the creation's job and the retry's
    assert await run_batch(db, storage)
    runs = [(i.status, i.attempts) for i in await items(db, batch)]
    assert runs == [("READY", 1), ("READY", 2), ("FAILED", 0)]  # the success ran once only
    assert await packages(db, a) == 2

    assert await import_recovery.retry_failed(db, batch.id) == 0  # nothing left: no new job
    assert await _batch_jobs(db, batch) == 2


async def test_a_retry_finds_the_package_made_meanwhile_and_makes_no_second(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    first = await create(db, storage, a, ("invoice-5.pdf", pdf(5)))
    [item] = await items(db, first)
    data = await _lose(storage, item.storage_key)
    assert await run_batch(db, storage)
    storage.objects[item.storage_key or ""] = data
    second = await create(db, storage, a, ("invoice-5-again.pdf", data))  # the same file
    assert await run_batch(db, storage)
    assert [i.status for i in await items(db, second)] == ["READY"]

    assert await import_recovery.retry_failed(db, first.id) == 1
    assert await run_batch(db, storage)
    [item] = await items(db, first)
    assert (item.status, item.reason, item.package_id) == ("DUPLICATE", "DUPLICATE_INVOICE", None)
    assert await packages(db, a) == 1


async def test_no_retry_past_the_attempt_cap(db: AsyncSession, a: Tenant) -> None:
    storage = FakeStorage()
    batch = await create(db, storage, a, ("invoice-6.pdf", pdf(6)))
    [item] = await items(db, batch)
    item.status, item.reason, item.attempts = "FAILED", "PROCESSING_ERROR", MAX_ATTEMPTS
    await db.commit()
    assert await import_recovery.retry_failed(db, batch.id) == 0
    assert [i.status for i in await items(db, batch)] == ["FAILED"]


async def test_cancel_takes_only_items_not_started(db: AsyncSession, a: Tenant) -> None:
    storage = FakeStorage()
    batch = await create(
        db, storage, a, ("invoice-7.pdf", pdf(7)), ("invoice-8.pdf", pdf(8)),
        ("bad.exe", b"MZ\0\0" + b"\0" * 60),
    )  # fmt: skip
    queued, running, refused = await items(db, batch)
    running.status, running.attempts = "PROCESSING", 1  # a live claim: mid-transaction
    running.claimed_at = queued.created_at
    await db.commit()

    assert await import_recovery.cancel_unstarted(db, batch.id) == 1
    queued, running, refused = await items(db, batch)
    assert (queued.status, queued.reason, queued.attempts) == ("CANCELLED", None, 0)
    assert queued.finished_at is not None
    assert (running.status, refused.status) == ("PROCESSING", "FAILED")
    assert await import_recovery.cancel_unstarted(db, batch.id) == 0  # idempotent
    assert await import_recovery.retry_failed(db, batch.id) == 0  # cancelled is not failed
    await run_batch(db, storage)
    assert (await items(db, batch))[0].status == "CANCELLED"  # the worker never starts it
    assert await packages(db, a) == 0


async def test_another_companys_batch_is_not_found(db: AsyncSession, a: Tenant, b: Tenant) -> None:
    other = AsyncSession(
        bind=await db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    async with other:
        theirs = (await create(other, FakeStorage(), b, ("invoice-1.pdf", pdf(1)))).id
    bind_tenant(db, a.company.id)
    for act in (import_recovery.retry_failed, import_recovery.cancel_unstarted):
        with pytest.raises(NotFound):
            await act(db, theirs)
    async with AsyncSession(bind=await db.connection()) as s:  # untouched, seen from `b`
        bind_tenant(s, b.company.id)
        q = select(ImportBatchItem.status).where(ImportBatchItem.batch_id == theirs)
        assert list(await s.scalars(q)) == ["QUEUED"]
