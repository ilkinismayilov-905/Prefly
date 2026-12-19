"""Races around the maker-checker switch and an unordered free-for-all (B-38b ③); helpers and
the forced-order races live in test_decision_races."""

import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import InvoicePackage
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services.company_policy import set_maker_checker
from payproof.services.package_query import load_states
from tests.integration.test_approval_parallel import committed  # noqa: F401 — fixture
from tests.integration.test_decision_races import (
    U2,
    _approve,
    _export,
    _files,
    _read,
    _reject,
    _rules,
    _run,
)
from tests.members import add_member


async def _policy(engine: AsyncEngine, admin: uuid.UUID, value: bool) -> str:
    async with AsyncSession(engine) as s:
        bind_tenant(s, COMPANY_ID)
        await set_maker_checker(s, actor_id=admin, value=value)
        await s.commit()
        return "ok"


async def test_policy_switch_and_a_preparers_approval_never_overlap(
    committed: AsyncEngine,  # noqa: F811
) -> None:
    async with AsyncSession(committed) as s:
        admin = await add_member(s, "x_admin", "admin")
        bind_tenant(s, COMPANY_ID)
        (await s.get_one(InvoicePackage, uid("pkg_1038"))).owner_id = U2
        await s.commit()
    async with AsyncSession(committed) as holder:  # the switch holds the company row
        bind_tenant(holder, COMPANY_ID)
        await set_maker_checker(holder, actor_id=admin, value=True)
        task = asyncio.create_task(_run(committed, _approve("pkg_1038")))
        await asyncio.sleep(0.3)
        assert not task.done()  # the approval waits for the policy decision
        await holder.commit()
    assert await task == "403"
    await _policy(committed, admin, False)
    assert await _run(committed, _approve("pkg_1038")) == "ok"
    _, approvals, _, _ = await _read(committed, "pkg_1038")
    assert [a.approver_id for a in approvals] == [U2]


async def test_parallel_free_for_all_stays_consistent(committed: AsyncEngine) -> None:  # noqa: F811
    await _files(committed)
    steps = [_approve("pkg_1038"), _reject("pkg_1038"), _rules("c1"), _export("pkg_1038", 2)]
    results = await asyncio.gather(*[_run(committed, s) for s in steps * 2])
    version, approvals, exports, _ = await _read(committed, "pkg_1038")
    assert results.count("ok") >= 1, results
    async with AsyncSession(committed) as s:
        bind_tenant(s, COMPANY_ID)
        [state] = await load_states(s, [uid("pkg_1038")])
    valid = [a for a in approvals if a.valid]
    assert all(a.package_version == version for a in valid)  # never valid on an old version
    assert len(valid) <= 1 and exports <= len(approvals)
    if exports:  # only an approved, never rejected version was exported
        assert approvals and results[1] != "ok" and results[5] != "ok"
    assert state.status.value != "APPROVED_READY" or valid
