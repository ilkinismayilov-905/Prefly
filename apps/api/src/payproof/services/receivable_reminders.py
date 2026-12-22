"""Async service for planning and cancelling tenant-scoped receivable reminders."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.reminders import plan_reminder_dates, reminder_idempotency_key
from payproof.repositories.models import Job
from payproof.repositories.models.receivables import ReceivableReminder

STATUS_PLANNED = "PLANNED"
STATUS_CANCELLED = "CANCELLED"


async def plan_for_receivable(
    session: AsyncSession,
    company_id: uuid.UUID,
    receivable_id: uuid.UUID,
    due_date: date | None,
    balance: Decimal,
    company_timezone: str,
    today: date | datetime,
    interval_days: int,
) -> list[ReceivableReminder]:
    """Plan and persist missing PLANNED reminders for a tenant's receivable."""
    if not isinstance(balance, Decimal):
        raise TypeError("Money amount must be Decimal, never float")

    planned_dates = plan_reminder_dates(
        due_date=due_date,
        balance=balance,
        company_timezone=company_timezone,
        today=today,
        interval_days=interval_days,
    )
    if not planned_dates:
        return []

    existing_stmt = sa.select(ReceivableReminder.reminder_date).where(
        ReceivableReminder.company_id == company_id,
        ReceivableReminder.receivable_id == receivable_id,
        ReceivableReminder.reminder_date.in_(planned_dates),
    )
    existing_result = await session.execute(existing_stmt)
    seen_dates = set(existing_result.scalars().all())

    created: list[ReceivableReminder] = []
    for reminder_date in planned_dates:
        if reminder_date in seen_dates:
            continue
        seen_dates.add(reminder_date)
        created.append(
            ReceivableReminder(
                company_id=company_id,
                receivable_id=receivable_id,
                reminder_date=reminder_date,
                idempotency_key=reminder_idempotency_key(receivable_id, reminder_date),
                status=STATUS_PLANNED,
            )
        )

    if not created:
        return []

    session.add_all(created)
    await session.flush()
    return created


async def cancel_for_receivable(
    session: AsyncSession,
    company_id: uuid.UUID,
    receivable_id: uuid.UUID,
) -> int:
    """Cancel all PLANNED reminders for a tenant's receivable."""
    planned_stmt = sa.select(ReceivableReminder).where(
        ReceivableReminder.company_id == company_id,
        ReceivableReminder.receivable_id == receivable_id,
        ReceivableReminder.status == STATUS_PLANNED,
    )
    result = await session.execute(planned_stmt)
    rows = list(result.scalars().all())
    if not rows:
        return 0

    for row in rows:
        row.status = STATUS_CANCELLED
    await session.flush()
    return len(rows)


async def enqueue_reminder_job(
    session: AsyncSession,
    company_id: uuid.UUID,
    receivable_id: uuid.UUID,
    due_date: date | None,
    balance: Decimal,
    company_timezone: str,
    today: date,
) -> Job:
    """Enqueue a tenant-scoped receivable reminder planning/cancellation job."""
    if not isinstance(balance, Decimal):
        raise TypeError("Money amount must be Decimal, never float")

    from payproof.worker.queue import PostgresQueue
    from payproof.worker.receivable_reminders import RECEIVABLE_REMINDERS_JOB

    payload: dict[str, Any] = {
        "receivable_id": str(receivable_id),
        "balance": str(balance),
        "due_date": due_date.isoformat() if due_date is not None else None,
        "company_timezone": company_timezone,
        "today": today.isoformat(),
    }
    return await PostgresQueue().enqueue(
        session,
        company_id=company_id,
        kind=RECEIVABLE_REMINDERS_JOB,
        payload=payload,
    )
