"""B-41 breakdowns: by owner, by creation day in the company time zone, problem customers."""

import datetime as dt
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.services.dashboard_breakdown import daily, owners, problem_customers
from payproof.services.package_query import load_states
from tests.integration.factories import add, make_tenant, package

BAKU = ZoneInfo("Asia/Baku")


async def test_breakdowns_cover_every_package_once(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, uid("company_a"))
    states = await load_states(db)
    assert sum(o.package_count for o in owners(states)) == len(states)
    assert sum(d.package_count for d in daily(states, BAKU)) == len(states)
    customers = problem_customers(states, {})
    assert customers
    for c in customers:
        mine = [s for s in states if s.package.customer_id == c.customer.id]
        assert c.blocked_package_count == sum(
            s.status.value in ("NEEDS_FIX", "NEEDS_REVIEW") for s in mine
        )


async def test_empty_period_has_no_trend() -> None:
    assert (daily([], BAKU), owners([]), problem_customers([], {})) == ([], [], [])


async def test_day_boundaries_use_the_time_zone(db: AsyncSession) -> None:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    late = dt.datetime(2026, 11, 3, 20, 30, tzinfo=dt.UTC)  # 00:30 on the 4th in Baku
    await add(db, package(t, "INV-TZ", created_at=late))
    states = await load_states(db)
    assert [d.date for d in daily(states, BAKU)] == [dt.date(2026, 11, 4)]
    assert [d.date for d in daily(states, ZoneInfo("UTC"))] == [dt.date(2026, 11, 3)]
    [c] = problem_customers(states, {states[0].package.id: 2})  # overdue tasks per package
    assert (c.customer.id, c.overdue_task_count) == (t.customer.id, 2)
