import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, async_sessionmaker

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Job
from payproof.seed.cli import seed
from payproof.seed.identity import COMPANY_ID
from payproof.worker.queue import PostgresQueue
from payproof.worker.receivable_reminders import (
    RECEIVABLE_REMINDERS_JOB,
    receivable_reminders_handler,
)
from payproof.worker.runner import run_once

queue = PostgresQueue()


def _worker(db_conn: AsyncConnection) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=db_conn, join_transaction_mode="create_savepoint", expire_on_commit=False
    )


async def _setup(db: AsyncSession) -> async_sessionmaker[AsyncSession]:
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    await db.commit()
    return _worker(await db.connection())


async def _enqueue(db: AsyncSession, payload: dict[str, Any]) -> Job:
    job = await queue.enqueue(
        db,
        company_id=COMPANY_ID,
        kind=RECEIVABLE_REMINDERS_JOB,
        payload=payload,
    )
    await db.commit()
    return job


async def test_positive_balance_plans_reminders_once(db: AsyncSession) -> None:
    """A positive balance with a due date plans reminders; re-running plans zero."""
    sessions = await _setup(db)
    payload: dict[str, Any] = {
        "receivable_id": str(uuid.uuid4()),
        "balance": "1500.00",
        "due_date": "2026-05-14",
        "company_timezone": "Asia/Baku",
        "today": "2026-05-04",
    }
    handlers = {RECEIVABLE_REMINDERS_JOB: receivable_reminders_handler()}

    first = await _enqueue(db, payload)
    assert await run_once(sessions, queue, handlers)
    await db.refresh(first)
    assert first.status == "SUCCEEDED"
    assert first.result is not None
    planned = first.result["planned"]
    assert isinstance(planned, int) and planned > 0
    assert await run_once(sessions, queue, handlers) is False

    second = await _enqueue(db, payload)
    assert await run_once(sessions, queue, handlers)
    await db.refresh(second)
    assert (second.status, second.result) == ("SUCCEEDED", {"planned": 0})


async def test_zero_balance_cancels_planned_reminders(db: AsyncSession) -> None:
    """A 0.00 balance cancels any PLANNED reminders and returns the cancelled count."""
    sessions = await _setup(db)
    receivable_id = str(uuid.uuid4())
    handlers = {RECEIVABLE_REMINDERS_JOB: receivable_reminders_handler()}

    plan_job = await _enqueue(
        db,
        {
            "receivable_id": receivable_id,
            "balance": "1500.00",
            "due_date": "2026-05-14",
            "company_timezone": "Asia/Baku",
            "today": "2026-05-04",
        },
    )
    assert await run_once(sessions, queue, handlers)
    await db.refresh(plan_job)
    assert plan_job.status == "SUCCEEDED"
    assert plan_job.result is not None
    planned = plan_job.result["planned"]
    assert isinstance(planned, int) and planned > 0

    cancel_job = await _enqueue(
        db,
        {"receivable_id": receivable_id, "balance": "0.00"},
    )
    assert await run_once(sessions, queue, handlers)
    await db.refresh(cancel_job)
    assert (cancel_job.status, cancel_job.result) == ("SUCCEEDED", {"cancelled": planned})

    again = await _enqueue(
        db,
        {"receivable_id": receivable_id, "balance": "0.00"},
    )
    assert await run_once(sessions, queue, handlers)
    await db.refresh(again)
    assert (again.status, again.result) == ("SUCCEEDED", {"cancelled": 0})
