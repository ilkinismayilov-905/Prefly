"""B-41: every dashboard count equals the length of `GET /v1/packages` with the same filters."""

import datetime as dt
from collections import defaultdict
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.seed.fixtures import uid
from payproof.services.dashboard import BAKU
from tests.api.test_contract import assert_matches
from tests.integration.factories import add, make_tenant, package

Auth = Callable[[str], dict[str, str]]
OPEN = "NEEDS_FIX,NEEDS_REVIEW"
FILTERS: list[dict[str, str]] = [
    {},
    {"status": "NEEDS_FIX"},
    {"status": OPEN},
    {"owner_id": str(uid("u1"))},
    {"customer_id": str(uid("c1"))},
    {"from": "2026-11-01", "to": "2026-11-05"},
    {"issue": "R-001"},
    {"q": "INV-104"},
]


async def _list(client: httpx.AsyncClient, h: dict[str, str], **params: str) -> list[Any]:
    r = await client.get("/v1/packages", params={**params, "limit": "200"}, headers=h)
    assert r.status_code == 200
    return list(r.json()["items"])


def _sums(items: list[Any]) -> list[tuple[str, str, int]]:
    by: dict[str, list[Decimal]] = defaultdict(list)
    for x in items:
        if x["total"]:
            by[x["total"]["currency"]].append(Decimal(x["total"]["amount"]))
    return [(str(sum(v, Decimal("0.00"))), c, len(v)) for c, v in sorted(by.items())]


def _totals(items: list[Any]) -> list[tuple[str, str, int]]:
    return [(t["total"]["amount"], t["total"]["currency"], t["package_count"]) for t in items]


@pytest.mark.parametrize("f", FILTERS, ids=lambda f: ",".join(f) or "none")
async def test_every_count_matches_the_filtered_list(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth, f: dict[str, str]
) -> None:
    h = auth("u2")
    r = await client.get("/v1/dashboard", params=f, headers=h)
    assert r.status_code == 200
    d = r.json()
    assert_matches("Dashboard", d)
    listed = await _list(client, h, **f)
    m = d["metrics"]
    assert d["package_count"] == len(listed) == sum(x["package_count"] for x in m["daily"])
    for status, n in d["status_counts"].items():
        assert n == sum(x["status"] == status for x in listed), status
    assert _totals(m["currency_totals"]) == _sums(listed)
    for o in m["owners"]:
        assert o["package_count"] == len(
            await _list(client, h, **{**f, "owner_id": o["owner"]["id"]})
        )
    blocked = [x for x in listed if x["status"] in OPEN.split(",")]
    assert m["blocked"]["package_count"] == len(blocked)  # distinct packages, not problems
    assert _totals(m["blocked"]["invoice_value"]) == _sums(blocked)
    for c in m["problem_customers"]:
        mine = [x for x in blocked if x["customer"]["id"] == c["customer"]["id"]]
        assert c["blocked_package_count"] == len(mine)
    today = dt.datetime.now(BAKU).date().isoformat()
    overdue = []
    for x in listed:
        t = await client.get("/v1/tasks", params={"package_id": x["id"], "limit": "200"}, headers=h)
        overdue += [i for i in t.json()["items"] if i["due_date"] < today]
    assert m["overdue_tasks"]["task_count"] == len(overdue)
    assert m["overdue_tasks"]["package_count"] == len({i["package"]["id"] for i in overdue})


async def test_empty_period_returns_no_trend(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    r = await client.get("/v1/dashboard", params={"from": "2031-01-01"}, headers=auth("u5"))
    m = r.json()["metrics"]
    assert (r.json()["package_count"], m["daily"], m["currency_totals"]) == (0, [], [])
    assert m["timings"] == {"processing": None, "first_resolution": None, "last_resolution": None}
    assert (m["blocked"]["invoice_value"], m["blocked"]["data_gap"]) == ([], False)


async def test_filters_are_validated_and_tenant_scoped(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    other = await make_tenant(seeded)
    await add(seeded, package(other, "INV-OTHER"))
    r = await client.get(
        "/v1/dashboard", params={"customer_id": str(other.customer.id)}, headers=auth("u1")
    )
    assert (r.status_code, r.json()["package_count"]) == (200, 0)
    bad = await client.get("/v1/dashboard", params={"status": "PAID"}, headers=auth("u1"))
    assert (bad.status_code, bad.json()["error"]["code"]) == (400, "VALIDATION_ERROR")
