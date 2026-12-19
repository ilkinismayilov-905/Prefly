"""Recovering an import batch (B-40b): retry its technical failures, cancel what has not started.

Retry: only items `domain.import_batch.can_retry` allows — FAILED with PROCESSING_ERROR, file
still stored, attempts left, batch not expired — go back to QUEUED and one batch job is queued.
A success, a duplicate, a refused file or an item a person must look at never runs again; a
retried item reuses its package key and the duplicate check, so it never makes a second package.
Cancel: QUEUED items only. A PROCESSING item is mid-transaction and is never touched; the row
lock decides a race with the worker's claim (which skips locked rows), so one of them wins.
Both run under the company's import lock (the one batch creation takes): parallel requests take
turns, the second sees the first's result and changes nothing. Tenant-bound: another company's
batch is NotFound."""

import datetime as dt
import uuid

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import NotFound
from payproof.core.settings import get_settings
from payproof.domain.import_batch import OPEN, ItemStatus, can_retry, expired
from payproof.repositories.models import ImportBatch, ImportBatchItem
from payproof.services.import_create import JOB, _too_many
from payproof.worker.queue import PostgresQueue


async def _locked_batch(session: AsyncSession, batch_id: uuid.UUID) -> ImportBatch:
    q = select(ImportBatch).where(ImportBatch.id == batch_id)
    batch = await session.scalar(q.execution_options(populate_existing=True))
    if batch is None:
        raise NotFound
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"import:{batch.company_id}"}
    )
    return batch


async def _items(s: AsyncSession, batch: ImportBatch, status: ItemStatus) -> list[ImportBatchItem]:
    q = (
        select(ImportBatchItem)
        .where(ImportBatchItem.batch_id == batch.id, ImportBatchItem.status == status)
        .order_by(ImportBatchItem.position)
        .with_for_update()  # a claim in flight finishes first; the status is then re-checked
        .execution_options(populate_existing=True)
    )
    return list(await s.scalars(q))


async def retry_failed(session: AsyncSession, batch_id: uuid.UUID) -> int:
    """How many items were queued again (0: nothing to retry, no job). Commits."""
    batch = await _locked_batch(session, batch_id)
    gone = expired(batch.created_at, dt.datetime.now(dt.UTC))  # its files are (being) purged
    failed = [] if gone else await _items(session, batch, ItemStatus.FAILED)
    rows = [
        r for r in failed if can_retry(r.status, r.reason, r.attempts, stored=bool(r.storage_key))
    ]
    if rows:
        limit = get_settings().import_max_open_items
        open_now = await session.scalar(
            select(func.count()).where(ImportBatchItem.status.in_(list(OPEN)))
        )  # tenant-bound
        if (open_now or 0) + len(rows) > limit:
            raise _too_many(limit, "TENANT_QUOTA")
        for r in rows:  # `attempts` stays: the cap counts every run
            r.status, r.reason = ItemStatus.QUEUED.value, None
            r.finished_at = r.claimed_at = None
        await PostgresQueue().enqueue(
            session, company_id=batch.company_id, kind=JOB, payload={"batch_id": str(batch.id)}
        )
    await session.commit()
    return len(rows)


async def cancel_unstarted(session: AsyncSession, batch_id: uuid.UUID) -> int:
    """How many QUEUED items were cancelled. Commits."""
    batch = await _locked_batch(session, batch_id)
    rows = await _items(session, batch, ItemStatus.QUEUED)
    now = dt.datetime.now(dt.UTC)
    for r in rows:
        r.status, r.finished_at = ItemStatus.CANCELLED.value, now
    await session.commit()
    return len(rows)
