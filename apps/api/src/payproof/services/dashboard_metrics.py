"""B-41 metrics over the dashboard's (already filtered) package states: money and breakdowns
(dashboard_money, dashboard_breakdown), processing and resolution times, overdue tasks. Two
queries, whatever the number of packages; day boundaries in the company time zone."""

import datetime as dt
import uuid
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import ApprovalRecord, ResolutionTask
from payproof.schemas import metrics as m
from payproof.services.dashboard_breakdown import daily, owners, problem_customers
from payproof.services.dashboard_money import blocked_value, per_currency
from payproof.services.package_query import PackageState


def _hours(spans: list[dt.timedelta]) -> m.Duration | None:
    if not spans:
        return None  # no sample: no number, never a fake zero
    seconds = sum((x.days * 86400 + x.seconds for x in spans), 0)  # ints: no float
    avg = Decimal(seconds) / Decimal(3600 * len(spans))
    return m.Duration(
        average_hours=str(avg.quantize(Decimal("0.1"), ROUND_HALF_UP)), sample_count=len(spans)
    )


async def build_metrics(
    session: AsyncSession, states: list[PackageState], *, now: dt.datetime, tz: ZoneInfo
) -> m.DashboardMetrics:
    ids = [st.package.id for st in states]
    tasks = await session.execute(
        select(
            ResolutionTask.package_id,
            ResolutionTask.due_date,
            ResolutionTask.created_at,
            ResolutionTask.resolved_at,
        ).where(ResolutionTask.package_id.in_(ids), ResolutionTask.deleted_at.is_(None))
    )
    first_approval = await session.execute(
        select(ApprovalRecord.package_id, func.min(ApprovalRecord.created_at))
        .where(ApprovalRecord.package_id.in_(ids))
        .group_by(ApprovalRecord.package_id)
    )
    approved = {pid: at for pid, at in first_approval.all()}
    today = now.astimezone(tz).date()
    overdue: dict[uuid.UUID, int] = defaultdict(int)
    first_task: dict[uuid.UUID, dt.datetime] = {}
    resolved: dict[uuid.UUID, list[dt.datetime]] = defaultdict(list)
    for pid, due, created, resolved_at in tasks.all():
        first_task[pid] = min(created, first_task.get(pid, created))
        if resolved_at is not None:  # CHECK: set exactly when RESOLVED
            resolved[pid].append(resolved_at)
        elif due < today:
            overdue[pid] += 1
    return m.DashboardMetrics(
        time_zone=str(tz),
        currency_totals=per_currency(states),
        owners=owners(states),
        daily=daily(states, tz),
        blocked=blocked_value(states),
        timings=m.Timings(
            processing=_hours(
                [
                    approved[x.package.id] - x.package.created_at
                    for x in states
                    if x.package.id in approved
                ]
            ),
            first_resolution=_hours([min(v) - first_task[pid] for pid, v in resolved.items()]),
            last_resolution=_hours([max(v) - first_task[pid] for pid, v in resolved.items()]),
        ),
        overdue_tasks=m.OverdueTasks(task_count=sum(overdue.values()), package_count=len(overdue)),
        problem_customers=problem_customers(states, overdue),
    )
