"""I-46b ①: an empty database comes up from nothing; running the migrations again, or the demo
seed again, over a database that already holds the demo snapshot changes nothing."""

import asyncio
from collections.abc import AsyncIterator, Callable

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from payproof.core.settings import get_settings
from payproof.repositories.base import bind_tenant
from payproof.repositories.orm import Base
from payproof.seed.cli import seed
from payproof.seed.identity import COMPANY_ID
from tests.conftest import _recreate_database, alembic_config


@pytest.fixture
async def scratch() -> AsyncIterator[tuple[str, AsyncEngine]]:
    """An empty `<db>_resil` database, dropped data and all on the next run."""
    base = make_url(get_settings().database_url)
    url = base.set(database=f"{base.database}_resil").render_as_string(hide_password=False)
    await _recreate_database(url)
    engine = create_async_engine(url)
    yield url, engine
    await engine.dispose()


async def _version(engine: AsyncEngine) -> str:
    async with engine.connect() as conn:
        return str((await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar())


async def _counts(engine: AsyncEngine) -> dict[str, int]:
    async with AsyncSession(engine) as s:
        bind_tenant(s, COMPANY_ID)
        return {
            t.name: (await s.execute(select(func.count()).select_from(t))).scalar_one()
            for t in Base.metadata.sorted_tables
        }


async def test_empty_database_migrates_and_a_second_run_changes_nothing(
    scratch: tuple[str, AsyncEngine],
) -> None:
    url, engine = scratch
    cfg = alembic_config(url)
    async with engine.connect() as conn:  # nothing exists yet
        assert (await conn.execute(text("SELECT to_regclass('alembic_version')"))).scalar() is None
    # alembic's env.py runs its own event loop: it cannot start inside this one
    await _in_thread(command.upgrade, cfg, "head")
    head = await _version(engine)
    assert all(v == 0 for v in (await _counts(engine)).values())  # an empty, usable schema
    await _in_thread(command.upgrade, cfg, "head")  # a restarted deploy runs it again
    assert await _version(engine) == head


async def test_demo_snapshot_survives_a_repeated_migration_and_seed(
    scratch: tuple[str, AsyncEngine],
) -> None:
    url, engine = scratch
    cfg = alembic_config(url)
    await _in_thread(command.upgrade, cfg, "head")
    async with AsyncSession(engine) as s:
        assert await seed(s) is True
        await s.commit()
    before = await _counts(engine)
    assert before["invoice_packages"] == 14
    await _in_thread(command.upgrade, cfg, "head")
    async with AsyncSession(engine) as s:
        assert await seed(s) is False
        await s.commit()
    assert await _counts(engine) == before


async def _in_thread(fn: Callable[[Config, str], None], cfg: Config, rev: str) -> None:
    await asyncio.to_thread(fn, cfg, rev)
