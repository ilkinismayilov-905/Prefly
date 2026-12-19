"""Batch TTL (B-40b), the `purge_upload_sessions` pattern for import batches: in every expired
batch of the bound company, unstarted (QUEUED) items are cancelled and the stored import files
of every finished item are deleted. Packages keep their own copies, so nothing a package needs
goes. A PROCESSING item is mid-transaction and left alone; while one remains, a follow-up purge
comes back after the claim lease. Idempotent: purged rows have no key, deleting a gone object
is a no-op. Objects go first, then the rows — a failure leaves them for the next run."""

import datetime as dt
import uuid

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.import_batch import BATCH_TTL, CLAIM_LEASE, OPEN, ItemStatus
from payproof.repositories.models import ImportBatch, ImportBatchItem
from payproof.services.import_create import PURGE_JOB
from payproof.storage.s3 import Storage
from payproof.worker.queue import PostgresQueue


async def purge_expired(session: AsyncSession, storage: Storage, company_id: uuid.UUID) -> int:
    """How many objects were deleted. The session must be bound to `company_id`."""
    now = dt.datetime.now(dt.UTC)
    old = select(ImportBatch.id).where(ImportBatch.created_at <= now - BATCH_TTL)
    it = ImportBatchItem
    in_old = it.batch_id.in_(old.scalar_subquery())
    done_with_file = and_(it.status.not_in(list(OPEN)), it.storage_key.is_not(None))
    rows = await session.scalars(
        select(it)
        .where(in_old, or_(it.status == ItemStatus.QUEUED, done_with_file))
        .order_by(it.id)
        .with_for_update(skip_locked=True)  # a claim in flight keeps its row; next run
    )
    purged = 0
    for item in list(rows):
        if item.storage_key:
            await storage.delete(item.storage_key)
            purged += 1
        if item.status == ItemStatus.QUEUED:
            item.status, item.finished_at = ItemStatus.CANCELLED.value, now
        item.storage_key = None
    await session.flush()
    still_open = await session.scalar(select(func.count()).where(in_old, it.status.in_(list(OPEN))))
    if still_open:
        again = await PostgresQueue().enqueue(
            session, company_id=company_id, kind=PURGE_JOB, payload={}
        )
        again.run_after = now + CLAIM_LEASE
    return purged
