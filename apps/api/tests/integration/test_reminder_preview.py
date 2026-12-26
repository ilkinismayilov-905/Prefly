"""Reminder preview: a draft only for an overdue balance, never sent (W-45)."""

import datetime as dt
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, NotFound
from payproof.repositories.base import bind_tenant
from payproof.services import receivables as svc
from payproof.services import reminder_preview as preview
from tests.integration.factories import Tenant, add, make_tenant, package

pytestmark = pytest.mark.asyncio

TODAY = dt.date(2026, 7, 15)


async def _open(
    db: AsyncSession, *, term: int | None, paid: str | None = None, basis: dt.date | None = None
) -> tuple[Tenant, "object"]:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    pkg = package(t, "INV-9")
    await add(db, pkg)
    rec = await svc.open_for_export(
        db,
        company_id=t.company.id,
        package_id=pkg.id,
        customer_id=t.customer.id,
        currency="AZN",
        amount=Decimal("6000.00"),
        basis_date=basis or dt.date(2026, 6, 1),
        payment_term_days=term,
    )
    if paid:
        await svc.record_payment(
            db,
            actor_id=t.user.id,
            company_id=t.company.id,
            receivable_id=rec.id,
            amount=Decimal(paid),
            currency="AZN",
            entry_date=dt.date(2026, 6, 10),
            reference="P-1",
        )
    return t, pkg.id


async def _reason(db: AsyncSession, t: Tenant, package_id: object) -> str:
    with pytest.raises(Conflict) as err:
        await preview.build(db, company_id=t.company.id, package_id=package_id, today=TODAY)  # type: ignore[arg-type]
    return str(err.value.details["reason"])


async def test_overdue_balance_gets_a_draft_with_the_current_balance(db: AsyncSession) -> None:
    t, package_id = await _open(db, term=30, paid="2000.00")  # due 07-01, balance 4000
    draft = await preview.build(db, company_id=t.company.id, package_id=package_id, today=TODAY)  # type: ignore[arg-type]
    assert draft.status == "DRAFT"
    assert "4000.00 AZN" in draft.subject and "2026-07-01" in draft.body
    assert t.customer.name in draft.body


async def test_no_draft_without_an_overdue_balance(db: AsyncSession) -> None:
    t, package_id = await _open(db, term=30, basis=dt.date(2026, 7, 10))  # due 08-09
    assert await _reason(db, t, package_id) == "NOT_OVERDUE"


async def test_a_paid_receivable_has_no_reminder(db: AsyncSession) -> None:
    t, package_id = await _open(db, term=30, paid="6000.00")
    assert await _reason(db, t, package_id) == "PAID"


async def test_an_unknown_due_date_is_not_treated_as_overdue(db: AsyncSession) -> None:
    t, package_id = await _open(db, term=None)
    assert await _reason(db, t, package_id) == "DUE_DATE_UNKNOWN"


async def test_unknown_package_is_not_found(db: AsyncSession) -> None:
    import uuid

    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    with pytest.raises(NotFound):
        await preview.build(db, company_id=t.company.id, package_id=uuid.uuid4(), today=TODAY)
