import asyncio

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent
from tests.integration.factories import Tenant, add, add_fails, package


def _event(t: Tenant, **over: object) -> AuditEvent:
    fields: dict[str, object] = {
        "action": "package.approved",
        "object_type": "approval",
        "message": "v1 · qayda dəsti v2",
        "correlation_id": "cid-test",
    }
    fields.update(over)
    return AuditEvent(company_id=t.company.id, **fields)


async def test_system_and_user_events(db: AsyncSession, a: Tenant) -> None:
    pkg = package(a)
    await add(db, pkg)
    system = _event(a, action="task.resolved", correlation_id="cid-1")  # actor NULL = system
    user = _event(a, actor_id=a.user.id, package_id=pkg.id, package_version=1, detail={"v": 1})
    await add(db, system, user)
    await db.refresh(system)
    assert (system.actor_id, system.detail) == (None, {})


async def test_audit_rows_cannot_be_updated(db: AsyncSession, a: Tenant) -> None:
    event = _event(a)
    await add(db, event)
    event.action = "package.deleted"
    with pytest.raises(IntegrityError):
        async with db.begin_nested():
            await db.flush()


@pytest.mark.parametrize("bulk", ["update", "delete"])
async def test_bulk_change_is_rejected(db: AsyncSession, a: Tenant, bulk: str) -> None:
    await add(db, _event(a))
    bind_tenant(db, a.company.id)
    stmt = update(AuditEvent).values(action="x.y") if bulk == "update" else delete(AuditEvent)
    with pytest.raises(IntegrityError):
        await db.execute(stmt)


async def test_message_is_required(db: AsyncSession, a: Tenant) -> None:
    await add_fails(db, _event(a, message=""))


@pytest.mark.parametrize("action", ["approved", "Package.Approved", "package.approved!"])
async def test_action_format(db: AsyncSession, a: Tenant, action: str) -> None:
    await add_fails(db, _event(a, action=action))


async def test_actor_must_be_member(db: AsyncSession, a: Tenant, b: Tenant) -> None:
    await add_fails(db, _event(a, actor_id=b.user.id))


async def test_correlation_id_is_required(db: AsyncSession, a: Tenant) -> None:
    await add_fails(db, _event(a, correlation_id=None))
    await add_fails(db, _event(a, correlation_id=""))


async def test_package_and_its_version_come_together(db: AsyncSession, a: Tenant) -> None:
    pkg = package(a)
    await add(db, pkg)
    await add_fails(db, _event(a, package_id=pkg.id))  # which version was audited?
    await add_fails(db, _event(a, package_version=1))
    await add(db, _event(a, package_id=pkg.id, package_version=1))


async def test_insert_works_and_truncate_still_resets(db: AsyncSession, a: Tenant) -> None:
    await add(db, _event(a), _event(a))
    bind_tenant(db, a.company.id)
    count = select(func.count()).select_from(AuditEvent)
    assert (await db.execute(count)).scalar_one() >= 2
    await db.execute(text("TRUNCATE audit_events"))  # demo reset / seed --reset path
    assert (await db.execute(count)).scalar_one() == 0


def _integrity_objects(url: str) -> set[str]:
    async def go() -> set[str]:
        engine = create_async_engine(url, poolclass=NullPool)
        async with engine.connect() as c:
            names = await c.execute(
                text(
                    "select conname from pg_constraint "
                    "where conrelid = 'audit_events'::regclass and contype = 'c' "
                    "union all select tgname from pg_trigger "
                    "where tgrelid = 'audit_events'::regclass and not tgisinternal"
                )
            )
            found = set(names.scalars())
        await engine.dispose()
        return found

    return asyncio.run(go())


def test_integrity_migration_goes_down_and_up(alembic_cfg: Config, test_db_url: str) -> None:
    new = {"ck_audit_events_correlation_present", "ck_audit_events_package_version_paired"}
    assert new | {"audit_events_append_only"} <= _integrity_objects(test_db_url)
    command.downgrade(alembic_cfg, "0017")
    left = _integrity_objects(test_db_url)
    assert not new & left and "audit_events_append_only" in left  # 0013's trigger stays
    command.upgrade(alembic_cfg, "head")
    assert new <= _integrity_objects(test_db_url)
