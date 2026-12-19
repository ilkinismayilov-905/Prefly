"""`process_import_batch` job (B-40a): the open items of one batch, at most `parallelism` at a
time, each in its own sessions and transactions (`services.import_process`). A run cut short
(timeout, crash) leaves the rest QUEUED/PROCESSING; the job's retry continues with them and
an item already done is skipped. Failed items are retried only on request (B-40b,
`services.import_recovery`); items still open after a run get a follow-up job (resume)."""

import asyncio
import datetime as dt
import uuid
from collections.abc import Awaitable, Callable, Iterable, Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.import_batch import CLAIM_LEASE, OPEN, ItemStatus, progress
from payproof.repositories.models import ImportBatchItem, Job
from payproof.services.import_process import Sessions, process_item
from payproof.storage.s3 import Storage
from payproof.worker.queue import BACKOFF, PostgresQueue
from payproof.worker.runner import Handler


async def bounded[T](items: Iterable[T], limit: int, fn: Callable[[T], Awaitable[None]]) -> None:
    """Runs `fn` on every item with at most `limit` running at once."""
    gate = asyncio.Semaphore(max(1, limit))

    async def one(x: T) -> None:
        async with gate:
            await fn(x)

    async with asyncio.TaskGroup() as tg:
        for x in items:
            tg.create_task(one(x))


def _items(batch_id: uuid.UUID) -> Any:
    return select(ImportBatchItem.id, ImportBatchItem.status).where(
        ImportBatchItem.batch_id == batch_id
    )


async def _resume_later(s: AsyncSession, job: Job, batch_id: uuid.UUID) -> None:
    """B-40b: items still open after this run — claimed by a run that may have died, or
    skipped while another transaction held them — get one follow-up job: when the oldest claim's
    lease ends, or shortly for a skipped QUEUED item. Committed with this job's result."""
    rows = await s.execute(
        select(ImportBatchItem.status, ImportBatchItem.claimed_at).where(
            ImportBatchItem.batch_id == batch_id, ImportBatchItem.status.in_(list(OPEN))
        )
    )
    now = dt.datetime.now(dt.UTC)
    due = [
        claimed + CLAIM_LEASE if status == ItemStatus.PROCESSING and claimed else now + BACKOFF
        for status, claimed in rows.all()
    ]
    if due:
        follow = await PostgresQueue().enqueue(
            s, company_id=job.company_id, kind=job.kind, payload={"batch_id": str(batch_id)}
        )
        follow.run_after = max(now, min(due))


def import_handler(sessions: Sessions, storage: Storage, parallelism: int) -> Handler:
    async def run(s: AsyncSession, job: Job) -> dict[str, Any]:
        batch_id, company_id = uuid.UUID(job.payload["batch_id"]), job.company_id
        rows = (await s.execute(_items(batch_id).order_by(ImportBatchItem.position))).all()
        todo = [item_id for item_id, status in rows if status in OPEN]

        async def one(item_id: uuid.UUID) -> None:
            await process_item(sessions, storage, company_id, item_id)

        await bounded(todo, parallelism, one)
        await _resume_later(s, job, batch_id)
        p = progress(status for _, status in (await s.execute(_items(batch_id))).all())
        return {"batch_id": str(batch_id), "ready": p.ready, "done": p.done, "total": p.total}

    async def failed(_: AsyncSession, __: Job) -> Sequence[str] | None:
        return None  # every item keeps its own state; nothing half-done to undo

    return Handler(run=run, failed=failed)
