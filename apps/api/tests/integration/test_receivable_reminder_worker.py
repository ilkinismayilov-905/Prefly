import datetime as dt
import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, async_sessionmaker

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Job
from payproof.services import receivables as svc
from payproof.worker.queue import PostgresQueue
from payproof.worker.receivable_reminders import (
    RECEIVABLE_REMINDERS_JOB,
    receivable_reminders_handler,
)
from payproof.worker.runner import run_once
from tests.integration.factories import add, make_tenant, package

queue = PostgresQueue()


def _worker(db_conn: AsyncConnection) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=db_conn, join_transaction_mode="create_savepoint", expire_on_commit=False
    )


async def _setup(
    db: AsyncSession,
) -> tuple[async_sessionmaker[AsyncSession], uuid.UUID, uuid.UUID]:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    pkg = package(t, "INV-7001")
    await add(db, pkg)
    rec = await svc.open_for_export(
        db,
        company_id=t.company.id,
        package_id=pkg.id,
        customer_id=t.customer.id,
        currency="AZN",
        amount=Decimal("1500.00"),
        basis_date=dt.date(2026, 3, 2),
        payment_term_days=30,
    )
    await db.commit()
    return _worker(await db.connection()), t.company.id, rec.id


async def _enqueue(db: AsyncSession, company_id: uuid.UUID, payload: dict[str, Any]) -> Job:
    job = await queue.enqueue(
        db,
        company_id=company_id,
        kind=RECEIVABLE_REMINDERS_JOB,
        payload=payload,
    )
    await db.commit()
    return job


async def test_positive_balance_plans_reminders_once(db: AsyncSession) -> None:
    """A positive balance with a due date plans reminders; re-running plans zero."""
    sessions, company_id, receivable_id = await _setup(db)
    handlers = {RECEIVABLE_REMINDERS_JOB: receivable_reminders_handler()}
    assert await run_once(sessions, queue, handlers) is True
    payload: dict[str, Any] = {
        "receivable_id": str(receivable_id),
        "balance": "1500.00",
        "due_date": "2026-04-01",
        "company_timezone": "Asia/Baku",
        "today": "2026-05-04",
    }

    first = await _enqueue(db, company_id, payload)
    assert await run_once(sessions, queue, handlers)
    await db.refresh(first)
    assert first.status == "SUCCEEDED"
    assert first.result is not None
    planned = first.result["planned"]
    assert isinstance(planned, int) and planned > 0
    assert await run_once(sessions, queue, handlers) is False

    second = await _enqueue(db, company_id, payload)
    assert await run_once(sessions, queue, handlers)
    await db.refresh(second)
    assert (second.status, second.result) == ("SUCCEEDED", {"planned": 0})


async def test_zero_balance_cancels_planned_reminders(db: AsyncSession) -> None:
    """A 0.00 balance cancels any PLANNED reminders and returns the cancelled count."""
    sessions, company_id, rec_id = await _setup(db)
    receivable_id = str(rec_id)
    handlers = {RECEIVABLE_REMINDERS_JOB: receivable_reminders_handler()}
    assert await run_once(sessions, queue, handlers) is True

    plan_job = await _enqueue(
        db,
        company_id,
        {
            "receivable_id": receivable_id,
            "balance": "1500.00",
            "due_date": "2026-04-01",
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
        company_id,
        {"receivable_id": receivable_id, "balance": "0.00"},
    )
    assert await run_once(sessions, queue, handlers)
    await db.refresh(cancel_job)
    assert (cancel_job.status, cancel_job.result) == ("SUCCEEDED", {"cancelled": planned})

    again = await _enqueue(
        db,
        company_id,
        {"receivable_id": receivable_id, "balance": "0.00"},
    )
    assert await run_once(sessions, queue, handlers)
    await db.refresh(again)
    assert (again.status, again.result) == ("SUCCEEDED", {"cancelled": 0})
