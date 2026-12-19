"""Truly parallel decisions (own sessions and connections, committed data) on one version:
exactly one is in force, the others get 409 — never two journal entries (B-38a Qəbul)."""

import asyncio
import datetime as dt
from collections.abc import Awaitable, Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from payproof.core.errors import PackageNotReady
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import PackageDecision
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services.approval import approve
from payproof.services.decision_actions import reject, return_for_revision
from tests.integration.test_approval_parallel import committed  # noqa: F401 — fixture

PKG = uid("pkg_1038")  # READY_FOR_APPROVAL, v1, rule set v2
ME = uid("u2")
Decide = Callable[[AsyncSession], Awaitable[object]]


async def _approve(s: AsyncSession) -> object:
    return await approve(
        s, actor_id=ME, package_id=PKG, expected_version=1, expected_rule_set_version=2
    )


async def _reject(s: AsyncSession) -> object:
    return await reject(
        s, actor_id=ME, package_id=PKG, expected_version=1, expected_rule_set_version=2,
        reason="Müştəri fakturanı tanımır",
    )  # fmt: skip


async def _return(s: AsyncSession) -> object:
    return await return_for_revision(
        s, actor_id=ME, package_id=PKG, expected_version=1, expected_rule_set_version=2,
        reason="Təhvil aktı imzasızdır", responsible_id=uid("u1"),
        required_work="İmzalı aktı yükləyin",
        due_date=dt.datetime.now(dt.UTC).date() + dt.timedelta(days=7),
    )  # fmt: skip


async def _run(engine: AsyncEngine, decide: Decide) -> str:
    async with AsyncSession(engine, expire_on_commit=False) as s:
        bind_tenant(s, COMPANY_ID)
        try:
            await decide(s)
        except PackageNotReady:
            return "409"
        await s.commit()
        return "200"


async def test_parallel_approve_reject_and_return_make_one_decision(
    committed: AsyncEngine,  # noqa: F811
) -> None:
    results = await asyncio.gather(
        *[_run(committed, d) for d in (_approve, _reject, _return, _reject, _approve)]
    )
    async with AsyncSession(committed) as s:
        bind_tenant(s, COMPANY_ID)
        rows = list(
            await s.scalars(select(PackageDecision).where(PackageDecision.package_id == PKG))
        )
    assert len(rows) == 1, [r.kind for r in rows]
    winner = rows[0].kind
    # the winner's own replays also answer 200 (idempotent); every other kind lost with 409
    same = {"APPROVE": (0, 4), "REJECT": (1, 3), "RETURN_FOR_REVISION": (2,)}[winner]
    assert [i for i, r in enumerate(results) if r == "200"] == list(same), results
