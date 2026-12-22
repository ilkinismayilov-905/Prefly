"""Receivable reminder job handler: plans or cancels tenant-scoped reminders."""

import uuid
from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import Job
from payproof.services.receivable_reminders import cancel_for_receivable, plan_for_receivable
from payproof.worker.runner import Handler

RECEIVABLE_REMINDERS_JOB = "receivable_reminder"
DEFAULT_INTERVAL_DAYS = 7


def _parse_decimal(value: Any) -> Decimal:
    if isinstance(value, (bool, float)) or not isinstance(value, (Decimal, str, int)):
        raise TypeError("Money amount must be Decimal, int, or str, never float")
    parsed = value if isinstance(value, Decimal) else Decimal(value)
    if not parsed.is_finite():
        raise ValueError("Money amount must be finite")
    return parsed


def _parse_today(value: Any) -> date | datetime:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        if "T" in value or " " in value:
            return datetime.fromisoformat(value)
        return date.fromisoformat(value)
    raise TypeError("Expected ISO date/datetime string, date, or datetime")


def _parse_date(value: Any) -> date | None:
    if value is None:
        return None
    parsed = _parse_today(value)
    return parsed.date() if isinstance(parsed, datetime) else parsed


def receivable_reminders_handler(interval_days: int = DEFAULT_INTERVAL_DAYS) -> Handler:
    async def run(s: AsyncSession, job: Job) -> dict[str, Any]:
        payload = job.payload
        receivable_id = uuid.UUID(str(payload["receivable_id"]))
        balance = _parse_decimal(payload["balance"])
        if balance == Decimal("0"):
            cancelled = await cancel_for_receivable(
                s, company_id=job.company_id, receivable_id=receivable_id
            )
            return {"cancelled": cancelled}

        tz = payload.get("company_timezone")
        if not isinstance(tz, str) or not tz:
            raise ValueError("Timezone must be a non-empty string")
        raw_interval = payload.get("interval_days")
        if isinstance(raw_interval, bool):
            raise TypeError("interval_days must be an integer")
        planned = await plan_for_receivable(
            s,
            company_id=job.company_id,
            receivable_id=receivable_id,
            due_date=_parse_date(payload.get("due_date")),
            balance=balance,
            company_timezone=tz,
            today=_parse_today(payload["today"]),
            interval_days=interval_days if raw_interval is None else int(raw_interval),
        )
        return {"planned": len(planned)}

    async def failed(_: AsyncSession, __: Job) -> Sequence[str] | None:
        return None

    return Handler(run=run, failed=failed)
