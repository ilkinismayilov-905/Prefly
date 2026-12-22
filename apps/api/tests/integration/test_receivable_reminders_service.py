"""Receivable reminders service: idempotent planning, cancellation, and tenant isolation."""

import datetime as dt
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models.receivables import Receivable, ReceivableReminder
from payproof.services import receivable_reminders as reminders_svc
from payproof.services import receivables as receivables_svc
from tests.integration.factories import Tenant, add, make_tenant, package

pytestmark = pytest.mark.asyncio

BASIS = dt.date(2026, 6, 1)
DUE_DATE = dt.date(2026, 7, 1)
TODAY = dt.date(2026, 7, 15)
BALANCE = Decimal("6000.00")
TIMEZONE = "UTC"
INTERVAL_DAYS = 7


async def _open(db: AsyncSession) -> tuple[Tenant, Receivable]:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    pkg = package(t, "INV-7001")
    await add(db, pkg)
    rec = await receivables_svc.open_for_export(
        db,
        company_id=t.company.id,
        package_id=pkg.id,
        customer_id=t.customer.id,
        currency="AZN",
        amount=BALANCE,
        basis_date=BASIS,
        payment_term_days=30,
    )
    return t, rec


async def _plan(
    db: AsyncSession, company_id: uuid.UUID, receivable_id: uuid.UUID
) -> list[ReceivableReminder]:
    return await reminders_svc.plan_for_receivable(
        db,
        company_id=company_id,
        receivable_id=receivable_id,
        due_date=DUE_DATE,
        balance=BALANCE,
        company_timezone=TIMEZONE,
        today=TODAY,
        interval_days=INTERVAL_DAYS,
    )


async def _fetch_reminders(
    db: AsyncSession, company_id: uuid.UUID, receivable_id: uuid.UUID
) -> list[ReceivableReminder]:
    stmt = (
        select(ReceivableReminder)
        .where(
            ReceivableReminder.company_id == company_id,
            ReceivableReminder.receivable_id == receivable_id,
        )
        .order_by(ReceivableReminder.reminder_date)
    )
    return list((await db.scalars(stmt)).all())


async def test_plan_for_receivable_is_idempotent(db: AsyncSession) -> None:
    t, rec = await _open(db)
    first = await _plan(db, t.company.id, rec.id)
    assert len(first) >= 1
    assert all(row.status == reminders_svc.STATUS_PLANNED for row in first)
    assert all(row.company_id == t.company.id for row in first)
    assert all(row.receivable_id == rec.id for row in first)

    second = await _plan(db, t.company.id, rec.id)
    assert second == []

    count = await db.scalar(
        select(func.count())
        .select_from(ReceivableReminder)
        .where(
            ReceivableReminder.company_id == t.company.id,
            ReceivableReminder.receivable_id == rec.id,
        )
    )
    assert count == len(first)


async def test_cancel_for_receivable_marks_planned_rows_cancelled(db: AsyncSession) -> None:
    t, rec = await _open(db)
    planned = await _plan(db, t.company.id, rec.id)
    assert len(planned) >= 1

    cancelled_count = await reminders_svc.cancel_for_receivable(
        db,
        company_id=t.company.id,
        receivable_id=rec.id,
    )
    assert cancelled_count == len(planned)

    rows = await _fetch_reminders(db, t.company.id, rec.id)
    assert len(rows) == len(planned)
    assert all(row.status == reminders_svc.STATUS_CANCELLED for row in rows)


async def test_cancel_for_another_company_changes_no_rows(db: AsyncSession) -> None:
    t, rec = await _open(db)
    planned = await _plan(db, t.company.id, rec.id)
    assert len(planned) >= 1
    expected = sorted(
        (row.reminder_date, row.idempotency_key, row.status) for row in planned
    )

    other_company_id = uuid.uuid4()
    cancelled_count = await reminders_svc.cancel_for_receivable(
        db,
        company_id=other_company_id,
        receivable_id=rec.id,
    )
    assert cancelled_count == 0

    rows = await _fetch_reminders(db, t.company.id, rec.id)
    assert [
        (row.reminder_date, row.idempotency_key, row.status) for row in rows
    ] == expected
    assert all(row.status == reminders_svc.STATUS_PLANNED for row in rows)
