"""B-40b ②, truly parallel (own sessions and connections, committed data): two retries, two
cancels, or a cancel racing the worker's claim on the same item — exactly one takes effect."""

import asyncio
import uuid
from collections.abc import Awaitable, Callable

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ImportBatch, ImportBatchItem, Job
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services import import_process, import_recovery
from tests.integration.test_approval_parallel import committed  # noqa: F401 — fixture

Act = Callable[[AsyncSession, uuid.UUID], Awaitable[int]]


async def _batch(engine: AsyncEngine, status: str, n: int) -> uuid.UUID:
    async with AsyncSession(engine, expire_on_commit=False) as s:
        bind_tenant(s, COMPANY_ID)
        batch = ImportBatch(
            id=uuid.uuid4(), created_by=uid("u1"), customer_id=uid("c2"), owner_id=uid("u1"),
            source="UPLOAD",
        )  # fmt: skip
        s.add(batch)
        await s.flush()
        failed = status == "FAILED"
        for pos in range(n):
            item = ImportBatchItem(
                batch_id=batch.id, position=pos, import_key=f"k{pos}", file_name=f"f{pos}.pdf",
                size_bytes=1, sha256="a" * 64, status=status, attempts=1 if failed else 0,
                reason="PROCESSING_ERROR" if failed else None,
                storage_key=f"import/{batch.id}/{pos}",
            )  # fmt: skip
            s.add(item)
        await s.commit()
        return batch.id


async def _run(engine: AsyncEngine, act: Act, batch_id: uuid.UUID) -> int:
    async with AsyncSession(engine, expire_on_commit=False) as s:
        bind_tenant(s, COMPANY_ID)
        return await act(s, batch_id)


async def _statuses(engine: AsyncEngine, batch_id: uuid.UUID) -> list[tuple[str, int]]:
    async with AsyncSession(engine) as s:
        bind_tenant(s, COMPANY_ID)
        q = select(ImportBatchItem.status, ImportBatchItem.attempts).where(
            ImportBatchItem.batch_id == batch_id
        )
        return [(st, n) for st, n in (await s.execute(q.order_by(ImportBatchItem.position)))]


async def test_two_parallel_retries_requeue_once(committed: AsyncEngine) -> None:  # noqa: F811
    batch_id = await _batch(committed, "FAILED", 3)
    retry = import_recovery.retry_failed
    results = await asyncio.gather(*[_run(committed, retry, batch_id) for _ in range(2)])
    assert sorted(results) == [0, 3]
    assert await _statuses(committed, batch_id) == [("QUEUED", 1)] * 3
    async with AsyncSession(committed) as s:
        jobs = select(func.count()).where(
            Job.kind == "process_import_batch", Job.payload["batch_id"].astext == str(batch_id)
        )
        assert await s.scalar(jobs) == 1  # one job, not one per request


async def test_two_parallel_cancels_cancel_once(committed: AsyncEngine) -> None:  # noqa: F811
    batch_id = await _batch(committed, "QUEUED", 3)
    cancel = import_recovery.cancel_unstarted
    results = await asyncio.gather(*[_run(committed, cancel, batch_id) for _ in range(2)])
    assert sorted(results) == [0, 3]
    assert await _statuses(committed, batch_id) == [("CANCELLED", 0)] * 3


async def _claim(s: AsyncSession, batch_id: uuid.UUID) -> int:
    item_id = await s.scalar(select(ImportBatchItem.id).where(ImportBatchItem.batch_id == batch_id))
    assert item_id is not None
    return 1 if await import_process._claim(s, item_id) else 0


async def test_cancel_racing_the_claim_has_one_winner(committed: AsyncEngine) -> None:  # noqa: F811
    for _ in range(5):  # either order may win; never both, never neither
        batch_id = await _batch(committed, "QUEUED", 1)
        cancel = import_recovery.cancel_unstarted
        await asyncio.gather(_run(committed, cancel, batch_id), _run(committed, _claim, batch_id))
        assert await _statuses(committed, batch_id) in ([("CANCELLED", 0)], [("PROCESSING", 1)])
