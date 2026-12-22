"""Receivable ledger service: payments, reversals, idempotent opening and overdue state (B-45a)."""

import datetime as dt
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput
from payproof.domain.receivables import PaidState
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent
from payproof.repositories.models.receivables import Receivable
from payproof.services import receivables as svc
from tests.integration.factories import Tenant, add, make_tenant, package

pytestmark = pytest.mark.asyncio

BASIS = dt.date(2026, 6, 1)


async def _open(
    db: AsyncSession, *, amount: str = "6000.00", term: int | None = None
) -> tuple[Tenant, Receivable, uuid.UUID]:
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
        amount=Decimal(amount),
        basis_date=BASIS,
        payment_term_days=term,
    )
    return t, rec, pkg.id


async def _pay(
    db: AsyncSession, t: Tenant, rec: Receivable, amount: str, reference: str, **kw: object
) -> uuid.UUID:
    entry = await svc.record_payment(
        db,
        actor_id=t.user.id,
        company_id=t.company.id,
        receivable_id=rec.id,
        amount=Decimal(amount),
        currency=str(kw.get("currency", "AZN")),
        entry_date=dt.date(2026, 6, 10),
        reference=reference,
    )
    return entry.id


async def test_example_balance_is_2500(db: AsyncSession) -> None:
    t, rec, package_id = await _open(db)
    await _pay(db, t, rec, "2000.00", "P-1")
    await _pay(db, t, rec, "1500.00", "P-2")
    view = await svc.get_view(db, company_id=t.company.id, package_id=package_id)
    assert view is not None
    assert view.balance == Decimal("2500.00")
    assert view.paid_state is PaidState.PARTIAL


async def test_duplicate_reference_is_refused(db: AsyncSession) -> None:
    t, rec, _ = await _open(db)
    await _pay(db, t, rec, "100.00", "SAME")
    with pytest.raises(Conflict) as exc:
        await _pay(db, t, rec, "100.00", "SAME")
    assert exc.value.details["reason"] == "DUPLICATE_REFERENCE"


async def test_overpayment_is_refused(db: AsyncSession) -> None:
    t, rec, _ = await _open(db)
    with pytest.raises(InvalidInput) as exc:
        await _pay(db, t, rec, "6000.01", "BIG")
    assert exc.value.details["reason"] == "OVERPAYMENT"


async def test_wrong_currency_is_refused(db: AsyncSession) -> None:
    t, rec, _ = await _open(db)
    with pytest.raises(InvalidInput) as exc:
        await _pay(db, t, rec, "10.00", "USD-1", currency="USD")
    assert exc.value.details["reason"] == "CURRENCY"


async def test_reversal_restores_balance_and_is_not_repeated(db: AsyncSession) -> None:
    t, rec, package_id = await _open(db)
    payment_id = await _pay(db, t, rec, "2000.00", "P-1")
    await svc.reverse_entry(
        db, actor_id=t.user.id, company_id=t.company.id, entry_id=payment_id, reference="R-1"
    )
    view = await svc.get_view(db, company_id=t.company.id, package_id=package_id)
    assert view is not None and view.balance == Decimal("6000.00")
    with pytest.raises(Conflict) as exc:
        await svc.reverse_entry(
            db, actor_id=t.user.id, company_id=t.company.id, entry_id=payment_id, reference="R-2"
        )
    assert exc.value.details["reason"] == "ALREADY_REVERSED"


async def test_open_for_export_is_idempotent_per_package(db: AsyncSession) -> None:
    t, rec, package_id = await _open(db)
    again = await svc.open_for_export(
        db,
        company_id=t.company.id,
        package_id=package_id,
        customer_id=t.customer.id,
        currency="AZN",
        amount=Decimal("6000.00"),
    )
    assert again.id == rec.id
    count = await db.scalar(
        select(func.count()).select_from(Receivable).where(Receivable.package_id == package_id)
    )
    assert count == 1


async def test_overdue_days_need_a_known_due_date(db: AsyncSession) -> None:
    t, _, package_known = await _open(db, term=30)
    known = await svc.get_view(
        db, company_id=t.company.id, package_id=package_known, today=dt.date(2026, 8, 1)
    )
    assert known is not None and known.overdue_days == 31

    second = package(t, "INV-7002")  # same tenant: one session is bound to one company
    await add(db, second)
    await svc.open_for_export(
        db,
        company_id=t.company.id,
        package_id=second.id,
        customer_id=t.customer.id,
        currency="AZN",
        amount=Decimal("500.00"),
        basis_date=BASIS,
        payment_term_days=None,
    )
    unknown = await svc.get_view(
        db, company_id=t.company.id, package_id=second.id, today=dt.date(2026, 8, 1)
    )
    assert unknown is not None and unknown.overdue_days is None


async def test_payment_and_reversal_are_audited(db: AsyncSession) -> None:
    t, rec, _ = await _open(db)
    payment_id = await _pay(db, t, rec, "100.00", "A-1")
    await svc.reverse_entry(
        db, actor_id=t.user.id, company_id=t.company.id, entry_id=payment_id, reference="A-2"
    )
    actions = set(
        (await db.scalars(select(AuditEvent.action).where(AuditEvent.object_id == rec.id))).all()
    )
    assert {"receivable.payment_recorded", "receivable.reversed"} <= actions
