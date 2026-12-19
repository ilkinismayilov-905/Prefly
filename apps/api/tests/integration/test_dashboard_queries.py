"""B-41: the dashboard runs a fixed number of queries, however many packages and tasks."""

import datetime as dt

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Company, Customer, ResolutionTask, User
from payproof.seed.cli import seed
from payproof.seed.fixtures import EXPECTED, uid
from payproof.services.dashboard import build_dashboard
from payproof.services.package_list import ListQuery
from tests.integration.factories import Tenant, add, package
from tests.integration.test_package_query import count_queries

NOW = dt.datetime.fromisoformat(EXPECTED["demo_now"])


async def test_dashboard_query_count_does_not_grow(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, uid("company_a"))
    with count_queries(db) as first:
        await build_dashboard(db, now=NOW)
    a = Tenant(
        company=await db.get(Company, uid("company_a")),  # type: ignore[arg-type]
        user=await db.get(User, uid("u1")),  # type: ignore[arg-type]
        customer=await db.get(Customer, uid("c1")),  # type: ignore[arg-type]
    )
    extra = [package(a, f"X-{i}") for i in range(5)]
    await add(db, *extra)
    await add(
        db,
        *(
            ResolutionTask(
                company_id=a.company.id,
                number=f"T-9{i}",
                package_id=p.id,
                rule_id="R-007",
                assignee_id=a.user.id,
                created_by=a.user.id,
                step="Yüklə",
                due_date=dt.date(2026, 11, 1),
            )
            for i, p in enumerate(extra)
        ),
    )
    with count_queries(db) as second:
        d = await build_dashboard(db, now=NOW, query=ListQuery(owner_id=uid("u1")))
    assert d.metrics.overdue_tasks.package_count >= 5
    # load_states (13) + task progress + recent approvals (3) + metrics (2): no N+1
    assert len(first) == len(second) <= 19
