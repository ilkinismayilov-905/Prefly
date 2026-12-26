"""Receivable report: filters, totals per currency, paging and tenant isolation (W-45)."""

import datetime as dt
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.receivables import PaidState
from payproof.repositories.base import TENANT_KEY, bind_tenant
from payproof.repositories.models import Customer
from payproof.services import receivable_report as report
from payproof.services import receivables as svc
from tests.integration.factories import Tenant, add, make_tenant, package

pytestmark = pytest.mark.asyncio

TODAY = dt.date(2026, 7, 15)


async def _receivable(
    db: AsyncSession,
    t: Tenant,
    number: str,
    amount: str,
    *,
    currency: str = "AZN",
    basis: dt.date | None = dt.date(2026, 6, 1),
    term: int | None = 30,
    customer: Customer | None = None,
    paid: list[str] | None = None,
) -> None:
    c = customer or t.customer
    pkg = package(t, number, currency=currency, customer_id=c.id)
    await add(db, pkg)
    rec = await svc.open_for_export(
        db,
        company_id=t.company.id,
        package_id=pkg.id,
        customer_id=c.id,
        currency=currency,
        amount=Decimal(amount),
        basis_date=basis,
        payment_term_days=term,
    )
    for i, p in enumerate(paid or []):
        await svc.record_payment(
            db,
            actor_id=t.user.id,
            company_id=t.company.id,
            receivable_id=rec.id,
            amount=Decimal(p),
            currency=currency,
            entry_date=dt.date(2026, 6, 10),
            reference=f"{number}-P{i}",
        )


async def _seed(db: AsyncSession) -> tuple[Tenant, Customer]:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    other = Customer(company_id=t.company.id, name="Beta MMC", external_id="C-B", voen="1402375612")
    await add(db, other)
    await _receivable(db, t, "INV-1", "6000.00", paid=["2000.00", "1500.00"])  # due 07-01, 14 late
    await _receivable(
        db, t, "INV-2", "1000.00", currency="USD", basis=dt.date(2026, 7, 10), customer=other
    )
    await _receivable(db, t, "INV-3", "500.00", term=None)  # due date unknown
    await _receivable(db, t, "INV-4", "300.00", paid=["300.00"])  # due 07-01, fully paid
    return t, other


async def _run(db: AsyncSession, t: Tenant, **kw: object) -> report.Report:
    return await report.build(
        db,
        company_id=t.company.id,
        today=TODAY,
        limit=50,
        offset=0,
        **kw,  # type: ignore[arg-type]
    )


async def test_rows_ordered_by_due_date_unknown_last(db: AsyncSession) -> None:
    t, _ = await _seed(db)
    r = await _run(db, t)
    assert [x.invoice_number for x in r.rows] == ["INV-1", "INV-4", "INV-2", "INV-3"]
    first = r.rows[0]
    assert (first.balance, first.paid_state, first.overdue_days, first.aging_bucket) == (
        Decimal("2500.00"), PaidState.PARTIAL, 14, "1-30",
    )  # fmt: skip
    assert r.rows[1].paid_state is PaidState.PAID and r.rows[1].aging_bucket == "CURRENT"
    assert r.rows[3].aging_bucket == "UNKNOWN" and r.rows[3].overdue_days is None
    assert r.total_count == 4


async def test_totals_are_per_currency_and_never_mixed(db: AsyncSession) -> None:
    t, _ = await _seed(db)
    r = await _run(db, t)
    by = {x.currency: x for x in r.totals}
    assert set(by) == {"AZN", "USD"}
    assert (by["AZN"].count, by["AZN"].amount, by["AZN"].balance) == (
        3, Decimal("6800.00"), Decimal("3000.00"),
    )  # fmt: skip
    assert by["AZN"].overdue_balance == Decimal("2500.00")  # unknown due date is not overdue
    assert (by["USD"].amount, by["USD"].overdue_balance) == (Decimal("1000.00"), Decimal("0.00"))


async def test_filters_and_excluded_unknown_due(db: AsyncSession) -> None:
    t, other = await _seed(db)
    usd = await _run(db, t, currency="USD")
    assert [x.invoice_number for x in usd.rows] == ["INV-2"]
    assert [x.currency for x in usd.totals] == ["USD"]
    beta = await _run(db, t, customer_id=other.id)
    assert [x.invoice_number for x in beta.rows] == ["INV-2"]
    ranged = await _run(db, t, due_from=dt.date(2026, 7, 1), due_to=dt.date(2026, 7, 31))
    assert [x.invoice_number for x in ranged.rows] == ["INV-1", "INV-4"]
    assert ranged.excluded_unknown_due == 1  # INV-3 is not hidden silently
    assert (await _run(db, t)).excluded_unknown_due == 0


async def test_paging_is_stable_and_totals_cover_every_page(db: AsyncSession) -> None:
    t, _ = await _seed(db)
    first = await report.build(db, company_id=t.company.id, today=TODAY, limit=3, offset=0)
    second = await report.build(db, company_id=t.company.id, today=TODAY, limit=3, offset=3)
    assert [x.invoice_number for x in first.rows] == ["INV-1", "INV-4", "INV-2"]
    assert [x.invoice_number for x in second.rows] == ["INV-3"]
    assert first.total_count == second.total_count == 4
    assert first.totals == second.totals


async def test_another_company_never_appears(db: AsyncSession) -> None:
    stranger = await make_tenant(db)
    bind_tenant(db, stranger.company.id)
    await _receivable(db, stranger, "INV-X", "99.00")
    db.info.pop(TENANT_KEY)  # a request binds one tenant; the test plays two
    t, _ = await _seed(db)
    r = await _run(db, t)
    assert "INV-X" not in [x.invoice_number for x in r.rows]
    assert sum(x.count for x in r.totals) == 4
