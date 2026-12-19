"""B-41 metrics: processing and resolution times, overdue tasks in the company time zone."""

import datetime as dt
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ApprovalRecord, InvoicePackage, ResolutionTask
from payproof.seed.cli import seed
from payproof.seed.fixtures import EXPECTED, uid
from payproof.services.dashboard_metrics import build_metrics
from payproof.services.package_query import load_states
from tests.integration.factories import Tenant, add, make_run, make_tenant, package

BAKU, UTC = ZoneInfo("Asia/Baku"), ZoneInfo("UTC")
NOW = dt.datetime.fromisoformat(EXPECTED["demo_now"])
H = dt.timedelta(hours=1)


def _task(t: Tenant, pkg_id: object, n: int, rule: str, **over: object) -> ResolutionTask:
    fields: dict[str, object] = {"due_date": dt.date(2026, 11, 10), "status": "OPEN", **over}
    return ResolutionTask(
        company_id=t.company.id, number=f"T-{n}", package_id=pkg_id, rule_id=rule,
        assignee_id=t.user.id, created_by=t.user.id, step="Sənədi yükləyin", **fields,
    )  # fmt: skip


async def test_empty_period_has_no_numbers(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, uid("company_a"))
    m = await build_metrics(db, [], now=NOW, tz=BAKU)
    assert m.time_zone == "Asia/Baku"
    t = m.timings
    assert (t.processing, t.first_resolution, t.last_resolution) == (None, None, None)
    assert (m.daily, m.problem_customers, m.overdue_tasks.task_count) == ([], [], 0)


async def test_overdue_uses_the_company_time_zone(db: AsyncSession) -> None:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    late = dt.datetime(2026, 11, 3, 20, 30, tzinfo=dt.UTC)  # 00:30 on the 4th in Baku
    pkg = package(t, "INV-TZ")
    await add(db, pkg)
    await add(
        db,
        _task(t, pkg.id, 1, "R-007", due_date=dt.date(2026, 11, 3)),  # overdue in Baku only
        _task(t, pkg.id, 2, "R-001", due_date=dt.date(2026, 11, 4)),  # due today
        _task(
            t,
            pkg.id,
            3,
            "R-003",
            due_date=dt.date(2026, 11, 1),
            status="RESOLVED",
            resolved_at=late,
        ),
    )
    states = await load_states(db)
    baku = await build_metrics(db, states, now=late, tz=BAKU)
    utc = await build_metrics(db, states, now=late, tz=UTC)
    assert (baku.overdue_tasks.task_count, baku.overdue_tasks.package_count) == (1, 1)
    assert (utc.overdue_tasks.task_count, utc.overdue_tasks.package_count) == (0, 0)
    assert baku.problem_customers[0].overdue_task_count == 1


async def test_processing_and_resolution_times(db: AsyncSession) -> None:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    run = await make_run(db, t)
    t0 = dt.datetime(2026, 11, 2, 6, 0, tzinfo=dt.UTC)
    pkg = await db.get(InvoicePackage, run.package_id)
    assert pkg is not None
    pkg.created_at = t0
    done = {"status": "RESOLVED"}
    await add(
        db,
        _task(t, pkg.id, 1, "R-007", created_at=t0 + H, resolved_at=t0 + 3 * H, **done),
        _task(t, pkg.id, 2, "R-001", created_at=t0 + 2 * H, resolved_at=t0 + 6 * H, **done),
        _task(t, pkg.id, 3, "R-003", created_at=t0 + 2 * H),  # still open
        ApprovalRecord(
            company_id=t.company.id, validation_run_id=run.id, package_id=pkg.id,
            package_version=1, requirement_set_id=run.requirement_set_id, approver_id=t.user.id,
            created_at=t0 + 30 * H + dt.timedelta(minutes=6),
        ),
    )  # fmt: skip
    m = (await build_metrics(db, await load_states(db), now=t0 + 48 * H, tz=BAKU)).timings
    assert m.processing is not None and m.first_resolution and m.last_resolution
    assert (m.processing.average_hours, m.processing.sample_count) == ("30.1", 1)
    # first and last resolution, from the first task of the package (1 h after creation)
    assert (m.first_resolution.average_hours, m.last_resolution.average_hours) == ("2.0", "5.0")
