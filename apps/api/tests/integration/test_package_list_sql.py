"""The SQL list path must give exactly what the in-memory path gives, page by page, for every
filter and sort it takes over; anything it cannot decide in SQL falls back to the old path."""

import datetime as dt
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.enums import PackageStatus
from payproof.repositories.base import bind_tenant
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services import package_list, package_list_sql
from payproof.services.package_query import load_states

SQL_SORTS = ["invoice_number", "customer", "invoice_date", "updated_at", "owner"]


def _queries() -> list[package_list.ListQuery]:
    out: list[package_list.ListQuery] = []
    for sort in SQL_SORTS:
        for sign in ("", "-"):
            for extra in (
                {},
                {"customer_id": uid("c1")},
                {"owner_id": uid("u1")},
                {"date_from": dt.date(2026, 11, 1)},
                {"date_to": dt.date(2026, 11, 5)},
            ):
                for limit in (3, 50):
                    out.append(package_list.ListQuery(sort=f"{sign}{sort}", limit=limit, **extra))
    return out


def _view(page: Any) -> tuple[list[Any], int, bool]:
    return [i.id for i in page.items], page.total_count, page.next_cursor is not None


async def test_sql_path_matches_memory_path(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    states = await load_states(db)
    for f in _queries():
        assert package_list_sql.handles(f)
        want = package_list.page(states, f)
        got = await package_list_sql.list_page(db, f)
        assert _view(got) == _view(want), f
        if want.next_cursor:  # the second page lines up too
            nxt = package_list.ListQuery(**{**f.__dict__, "cursor": want.next_cursor})
            assert _view(await package_list_sql.list_page(db, nxt)) == _view(
                package_list.page(states, nxt)
            ), nxt


@pytest.mark.parametrize(
    "f",
    [
        package_list.ListQuery(q="INV-1042"),
        package_list.ListQuery(statuses=frozenset({PackageStatus.NEEDS_FIX})),
        package_list.ListQuery(issue="R-001"),
        package_list.ListQuery(sort="status"),
        package_list.ListQuery(sort="-total"),
        package_list.ListQuery(sort="blocking"),
        package_list.ListQuery(sort="-problem_age"),
    ],
)
async def test_what_needs_derived_state_falls_back(f: package_list.ListQuery) -> None:
    assert not package_list_sql.handles(f)
