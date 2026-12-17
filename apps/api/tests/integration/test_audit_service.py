from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from payproof.core.logging import correlation_id
from payproof.repositories.base import TenantContextMissing, bind_tenant
from payproof.repositories.models import AuditEvent, InvoicePackage, Job
from payproof.services.audit import record
from payproof.worker.queue import PostgresQueue
from payproof.worker.runner import Handler, run_once
from tests.integration.factories import Tenant, add, package


async def test_record_takes_tenant_version_and_correlation_id(db: AsyncSession, a: Tenant) -> None:
    pkg = package(a, version=3)
    await add(db, pkg)
    bind_tenant(db, a.company.id)
    token = correlation_id.set("cid-audit")
    try:
        event = await record(
            db,
            actor_id=a.user.id,
            action="package.approved",
            message="v3 · qayda dəsti v2",
            object_type="approval",
            package=pkg,
            detail={"requirement_set_version": 2},
        )
    finally:
        correlation_id.reset(token)
    assert (event.company_id, event.package_id, event.package_version) == (
        a.company.id,
        pkg.id,
        3,
    )
    assert (event.correlation_id, event.detail) == ("cid-audit", {"requirement_set_version": 2})
    assert event.id is not None and event.created_at is not None


async def test_system_event_without_package(db: AsyncSession, a: Tenant) -> None:
    bind_tenant(db, a.company.id)
    event = await record(db, actor_id=None, action="rules.changed", message="Qayda dəsti v3")
    assert (event.actor_id, event.package_id, event.package_version) == (None, None, None)


async def test_needs_a_tenant(db: AsyncSession, a: Tenant) -> None:
    with pytest.raises(TenantContextMissing):
        await record(db, actor_id=None, action="rules.changed", message="x")
    # system jobs (seed, worker) name the company explicitly
    event = await record(
        db, actor_id=None, action="rules.changed", message="x", company_id=a.company.id
    )
    assert event.company_id == a.company.id


async def test_event_outside_a_request_still_gets_a_correlation_id(
    db: AsyncSession, a: Tenant
) -> None:
    bind_tenant(db, a.company.id)
    assert correlation_id.get() is None  # CLI / script: no request around it
    first = await record(db, actor_id=None, action="rules.changed", message="x")
    second = await record(db, actor_id=None, action="rules.changed", message="y")
    assert first.correlation_id and second.correlation_id
    assert first.correlation_id != second.correlation_id


async def test_worker_events_carry_the_job_correlation_id(db: AsyncSession, a: Tenant) -> None:
    pkg = package(a, version=2)
    await add(db, pkg)
    queue = PostgresQueue()
    job = await queue.enqueue(db, company_id=a.company.id, kind="create_package", payload={})
    await db.commit()
    written: list[AuditEvent] = []

    async def run(s: AsyncSession, _: Job) -> dict[str, Any]:
        loaded = await s.get_one(InvoicePackage, pkg.id)
        written.append(
            await record(s, actor_id=None, action="document.extracted", message="x", package=loaded)
        )
        return {}

    async def failed(_: AsyncSession, __: Job) -> None:
        return None

    sessions = async_sessionmaker(
        bind=await db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    assert await run_once(sessions, queue, {"create_package": Handler(run, failed)})
    [event] = written
    assert event.correlation_id == f"job-{job.id.hex}"
    assert (event.actor_id, event.package_version) == (None, 2)
    assert event.created_at is not None
    assert correlation_id.get() is None  # reset after the job
