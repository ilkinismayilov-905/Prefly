"""`process_import_batch` job (B-40a): the open items of one batch, at most `parallelism` at a
time, each in its own sessions and transactions (`services.import_process`). A run cut short
(timeout, crash) leaves the rest QUEUED/PROCESSING; the job's retry continues with them and
an item already done is skipped. Failed items are not retried here (B-40b)."""

import asyncio
import uuid
from collections.abc import Awaitable, Callable, Iterable, Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.import_batch import OPEN, progress
from payproof.repositories.models import ImportBatchItem, Job
from payproof.services.import_process import Sessions, process_item
from payproof.storage.s3 import Storage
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


def import_handler(sessions: Sessions, storage: Storage, parallelism: int) -> Handler:
    async def run(s: AsyncSession, job: Job) -> dict[str, Any]:
        batch_id, company_id = uuid.UUID(job.payload["batch_id"]), job.company_id
        rows = (await s.execute(_items(batch_id).order_by(ImportBatchItem.position))).all()
        todo = [item_id for item_id, status in rows if status in OPEN]

        async def one(item_id: uuid.UUID) -> None:
            await process_item(sessions, storage, company_id, item_id)

        await bounded(todo, parallelism, one)
        p = progress(status for _, status in (await s.execute(_items(batch_id))).all())
        return {"batch_id": str(batch_id), "ready": p.ready, "done": p.done, "total": p.total}

    async def failed(_: AsyncSession, __: Job) -> Sequence[str] | None:
        return None  # every item keeps its own state; nothing half-done to undo

    return Handler(run=run, failed=failed)
