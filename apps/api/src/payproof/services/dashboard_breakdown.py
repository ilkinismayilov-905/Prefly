"""B-41 breakdowns of the dashboard's (already filtered) package states by owner, creation day
(company time zone) and customer. Each package lands in exactly one group."""

import datetime as dt
import uuid
from collections import defaultdict
from collections.abc import Iterable, Mapping
from zoneinfo import ZoneInfo

from payproof.schemas import metrics as m
from payproof.schemas import packages as s
from payproof.schemas.auth import UserRef
from payproof.services.dashboard_money import OPEN, per_currency
from payproof.services.package_query import PackageState


def owners(states: Iterable[PackageState]) -> list[m.OwnerCount]:
    by_owner: dict[uuid.UUID, list[PackageState]] = defaultdict(list)
    for st in states:
        by_owner[st.package.owner_id].append(st)
    return [
        m.OwnerCount(
            owner=UserRef(
                id=g[0].owner.id,
                full_name=g[0].owner.full_name,
                title=g[0].owner.title,
                role=g[0].owner_role,
            ),
            package_count=len(g),
            amounts=per_currency(g),
        )
        for g in sorted(by_owner.values(), key=lambda g: g[0].owner.full_name)
    ]


def daily(states: Iterable[PackageState], tz: ZoneInfo) -> list[m.DayCount]:
    """Packages per creation day in `tz`; a day without packages is absent, not a zero."""
    by_day: dict[dt.date, list[PackageState]] = defaultdict(list)
    for st in states:
        by_day[st.package.created_at.astimezone(tz).date()].append(st)
    return [
        m.DayCount(date=day, package_count=len(g), amounts=per_currency(g))
        for day, g in sorted(by_day.items())
    ]


def problem_customers(
    states: Iterable[PackageState], overdue: Mapping[uuid.UUID, int]
) -> list[m.ProblemCustomer]:
    """Customers with a blocked package or an overdue task (`overdue`: tasks per package)."""
    by_customer: dict[uuid.UUID, list[PackageState]] = defaultdict(list)
    for st in states:
        by_customer[st.package.customer_id].append(st)
    out = []
    for group in by_customer.values():
        blocked = [st for st in group if st.status in OPEN]
        late = sum(overdue.get(st.package.id, 0) for st in group)
        if blocked or late:
            out.append(
                m.ProblemCustomer(
                    customer=s.CustomerRef(
                        id=group[0].package.customer_id, name=group[0].customer_name
                    ),
                    blocked_package_count=len(blocked),
                    overdue_task_count=late,
                    blocked_value=per_currency(blocked),
                )
            )
    return sorted(
        out, key=lambda c: (-c.blocked_package_count, -c.overdue_task_count, c.customer.name)
    )
