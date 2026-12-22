import datetime as dt
import uuid
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.services import receivables as svc
from payproof.services.receivable_reminders import enqueue_reminder_job
from tests.integration.factories import add, make_tenant, package


async def _setup(db: AsyncSession) -> tuple[uuid.UUID, uuid.UUID]:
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
    return t.company.id, rec.id


async def test_enqueue_reminder_job_persists_decimal_and_iso_payload(
    db: AsyncSession,
) -> None:
    """Enqueuing with a Decimal balance persists kind, tenant, and serialized payload."""
    company_id, receivable_id = await _setup(db)

    job = await enqueue_reminder_job(
        db,
        company_id=company_id,
        receivable_id=receivable_id,
        due_date=dt.date(2026, 4, 1),
        balance=Decimal("1500.00"),
        company_timezone="Asia/Baku",
        today=dt.date(2026, 5, 4),
    )
    await db.commit()
    await db.refresh(job)

    assert job.kind == "receivable_reminder"
    assert job.company_id == company_id
    assert job.payload["receivable_id"] == str(receivable_id)
    assert job.payload["balance"] == "1500.00"
    assert job.payload["due_date"] == "2026-04-01"
    assert job.payload["company_timezone"] == "Asia/Baku"
    assert job.payload["today"] == "2026-05-04"


async def test_enqueue_reminder_job_rejects_float_balance(db: AsyncSession) -> None:
    """Passing a float balance raises TypeError before enqueuing."""
    company_id, receivable_id = await _setup(db)
    invalid_balance: Any = 1500.0

    with pytest.raises(TypeError):
        await enqueue_reminder_job(
            db,
            company_id=company_id,
            receivable_id=receivable_id,
            due_date=dt.date(2026, 4, 1),
            balance=invalid_balance,
            company_timezone="Asia/Baku",
            today=dt.date(2026, 5, 4),
        )
