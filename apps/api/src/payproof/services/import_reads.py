"""Reading import batches (B-40a): one batch with its items, or a page of the company's batches,
each with progress counters computed from its items at read time (never stored). Tenant-bound:
another company's batch is NotFound."""

import uuid
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import NotFound
from payproof.domain.import_batch import Progress, progress
from payproof.repositories.models import ImportBatch, ImportBatchItem


async def get(
    session: AsyncSession, batch_id: uuid.UUID
) -> tuple[ImportBatch, list[ImportBatchItem], Progress]:
    batch = await session.scalar(select(ImportBatch).where(ImportBatch.id == batch_id))
    if batch is None:
        raise NotFound
    rows = await session.scalars(
        select(ImportBatchItem)
        .where(ImportBatchItem.batch_id == batch.id)
        .order_by(ImportBatchItem.position)
        .execution_options(populate_existing=True)  # the worker writes in its own sessions
    )
    items = list(rows)
    return batch, items, progress(i.status for i in items)


async def page(
    session: AsyncSession, offset: int, limit: int
) -> tuple[list[tuple[ImportBatch, Progress]], int | None]:
    """Newest first; the second value is the next offset, None on the last page."""
    found = list(
        await session.scalars(
            select(ImportBatch)
            .order_by(ImportBatch.created_at.desc(), ImportBatch.id.desc())
            .offset(offset)
            .limit(limit + 1)
        )
    )
    more, batches = len(found) > limit, found[:limit]
    statuses: defaultdict[uuid.UUID, list[str]] = defaultdict(list)
    if batches:
        counted = await session.execute(
            select(ImportBatchItem.batch_id, ImportBatchItem.status, func.count())
            .where(ImportBatchItem.batch_id.in_([b.id for b in batches]))
            .group_by(ImportBatchItem.batch_id, ImportBatchItem.status)
        )
        for batch_id, status, n in counted.all():
            statuses[batch_id] += [status] * n
    out = [(b, progress(statuses[b.id])) for b in batches]
    return out, offset + limit if more else None
