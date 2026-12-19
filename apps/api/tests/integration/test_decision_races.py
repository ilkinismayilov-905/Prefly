"""Decision, export, rule update and policy change racing on one package (B-38b ③), with real
sessions on committed data. Orders are forced: a holder takes the package lock, the others
queue behind it in a known order. Whatever the order, exactly one consistent outcome: no
export or approval of a version the caller did not see (409), no export of an unapproved or
rejected version, a replay writes no new event."""

import asyncio
import datetime as dt
import uuid
from collections.abc import Awaitable, Callable
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from payproof.core.errors import Conflict, DomainError, Forbidden, PackageNotReady
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    ApprovalRecord,
    AuditEvent,
    DocumentVersion,
    ExportRecord,
    InvoicePackage,
)
from payproof.seed.files import store_placeholders
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.seed.packages import version_id
from payproof.services.approval import approve
from payproof.services.decision_actions import reject
from payproof.services.export import export
from payproof.services.requirements import NewRules, create_rule_set, latest
from payproof.storage.s3 import get_storage
from tests.integration.test_approval_parallel import committed  # noqa: F401 — fixture

Step = Callable[[AsyncSession], Awaitable[object]]
U1, U2 = uid("u1"), uid("u2")


def _approve(pkg: str, version: int = 1, rs: int = 2, actor: uuid.UUID = U2) -> Step:
    return lambda s: approve(
        s, actor_id=actor, package_id=uid(pkg), expected_version=version,
        expected_rule_set_version=rs,
    )  # fmt: skip


def _reject(pkg: str) -> Step:
    return lambda s: reject(
        s, actor_id=U2, package_id=uid(pkg), expected_version=1, expected_rule_set_version=2,
        reason="Müştəri fakturanı tanımır",
    )  # fmt: skip


def _export(pkg: str, rs: int) -> Step:
    return lambda s: export(
        s, get_storage(), actor_id=U1, package_id=uid(pkg), expected_version=1,
        expected_rule_set_version=rs, version_ids=[version_id(pkg, "invoice", 1)],
    )  # fmt: skip


async def _new_rules(s: AsyncSession, customer: str) -> object:
    cur = await latest(s, uid(customer))
    assert cur is not None
    new = NewRules(
        require_po=cur.require_po, require_delivery=cur.require_delivery,
        require_signature=cur.require_signature, tolerance=cur.tolerance + Decimal("0.01"),
        effective_from=dt.datetime.now(dt.UTC).date(), reason="Yarış testi: tolerans dəyişir",
        expected_version=cur.version, price_tolerance=cur.price_tolerance,
    )  # fmt: skip
    return await create_rule_set(s, actor_id=U2, customer_id=uid(customer), new=new)


def _rules(customer: str) -> Step:
    return lambda s: _new_rules(s, customer)


async def _run(engine: AsyncEngine, step: Step) -> str:
    async with AsyncSession(engine, expire_on_commit=False) as s:
        bind_tenant(s, COMPANY_ID)
        try:
            await step(s)
        except DomainError as e:
            return {Conflict: "409", PackageNotReady: "not_ready", Forbidden: "403"}.get(
                type(e), type(e).__name__
            )
        await s.commit()
        return "ok"


async def _queued(engine: AsyncEngine, pkg: str, *steps: Step) -> list[str]:
    """Hold `pkg`'s row lock, queue `steps` behind it one after another, then let go."""
    async with AsyncSession(engine) as holder:
        await holder.execute(
            text("SELECT 1 FROM invoice_packages WHERE id = :id FOR UPDATE"), {"id": uid(pkg)}
        )
        tasks = []
        for step in steps:
            tasks.append(asyncio.create_task(_run(engine, step)))
            await asyncio.sleep(0.3)  # this one is waiting on the lock before the next starts
        await holder.rollback()
    return list(await asyncio.gather(*tasks))


async def _read(engine: AsyncEngine, pkg: str) -> tuple[int, list[ApprovalRecord], int, int]:
    async with AsyncSession(engine) as s:
        bind_tenant(s, COMPANY_ID)
        p = await s.get_one(InvoicePackage, uid(pkg))
        q = select(ApprovalRecord).where(ApprovalRecord.package_id == p.id)
        approvals = list(await s.scalars(q))
        n = select(func.count()).select_from(ExportRecord).where(ExportRecord.package_id == p.id)
        events = await s.scalar(select(func.count()).select_from(AuditEvent))
        return p.version, approvals, await s.scalar(n) or 0, events or 0


async def _files(engine: AsyncEngine) -> None:
    async with AsyncSession(engine) as s:
        bind_tenant(s, COMPANY_ID)
        await store_placeholders(get_storage(), (await s.scalars(select(DocumentVersion))).all())


async def test_approval_then_rule_update_invalidates_it(committed: AsyncEngine) -> None:  # noqa: F811
    assert await _queued(committed, "pkg_1038", _approve("pkg_1038"), _rules("c1")) == ["ok", "ok"]
    version, approvals, exports, _ = await _read(committed, "pkg_1038")
    assert version == 2
    assert [(a.package_version, a.valid) for a in approvals] == [(1, False)]
    assert exports == 0


async def test_rule_update_then_approval_of_the_old_version_is_409(committed: AsyncEngine) -> None:  # noqa: F811
    assert await _queued(committed, "pkg_1038", _rules("c1"), _approve("pkg_1038")) == ["ok", "409"]
    version, approvals, _, events = await _read(committed, "pkg_1038")
    assert (version, approvals) == (2, [])
    # replay of the stale request: same answer, nothing written
    assert await _run(committed, _approve("pkg_1038")) == "409"
    assert (await _read(committed, "pkg_1038"))[3] == events


async def test_export_then_rule_update_leaves_the_exported_version_alone(
    committed: AsyncEngine,  # noqa: F811
) -> None:
    await _files(committed)
    steps = (_export("pkg_1035", 1), _rules("c2"))
    assert await _queued(committed, "pkg_1035", *steps) == ["ok", "ok"]
    version, approvals, exports, events = await _read(committed, "pkg_1035")
    assert (version, exports) == (1, 1)  # the exported version keeps its rules and approval
    assert [a.valid for a in approvals] == [True]
    assert await _run(committed, _export("pkg_1035", 1)) == "ok"  # idempotent replay
    assert (await _read(committed, "pkg_1035"))[2:] == (1, events)


async def test_rule_update_then_export_of_the_old_version_is_409(committed: AsyncEngine) -> None:  # noqa: F811
    await _files(committed)
    steps = (_rules("c2"), _export("pkg_1035", 1))
    assert await _queued(committed, "pkg_1035", *steps) == ["ok", "409"]
    version, approvals, exports, _ = await _read(committed, "pkg_1035")
    assert (version, exports) == (2, 0)
    assert [a.valid for a in approvals] == [False]


async def test_reject_first_blocks_approval_and_export(committed: AsyncEngine) -> None:  # noqa: F811
    await _files(committed)
    steps = (_reject("pkg_1038"), _approve("pkg_1038"), _export("pkg_1038", 2))
    assert await _queued(committed, "pkg_1038", *steps) == ["ok", "not_ready", "not_ready"]
    _, approvals, exports, events = await _read(committed, "pkg_1038")
    assert (approvals, exports) == ([], 0)
    assert await _run(committed, _reject("pkg_1038")) == "ok"  # replay: no new event
    assert (await _read(committed, "pkg_1038"))[3] == events


async def test_approve_first_then_export_and_a_late_reject(committed: AsyncEngine) -> None:  # noqa: F811
    await _files(committed)
    steps = (_approve("pkg_1038"), _export("pkg_1038", 2), _reject("pkg_1038"))
    assert await _queued(committed, "pkg_1038", *steps) == ["ok", "ok", "not_ready"]
    _, approvals, exports, _ = await _read(committed, "pkg_1038")
    assert ([a.valid for a in approvals], exports) == ([True], 1)
