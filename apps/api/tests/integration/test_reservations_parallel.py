"""Two packages race for one delivery note's quantity (B-37c): real, committed transactions."""

import asyncio
from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from payproof.domain.matching import MatchCode
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Allocation
from payproof.seed.cli import reset
from payproof.services.linking import locked_package
from payproof.services.reservations import Refused, Reserved, Wanted, reserve
from tests.integration.factories import MatchedPackage, make_matched_package, make_tenant

Pair = tuple[MatchedPackage, MatchedPackage]


@pytest.fixture
async def pair(db_engine: AsyncEngine) -> AsyncIterator[Pair]:
    """Copies of note TS-77 (450) in two invoices of one order; wiped afterwards so the
    rolled-back tests that follow still start from an empty database."""
    async with AsyncSession(db_engine, expire_on_commit=False) as s:
        t = await make_tenant(s)
        first = await make_matched_package(s, t, note_number="TS-77")
        second = await make_matched_package(s, t, same_order_as=first, note_number="TS-77")
        await s.commit()
    try:
        yield first, second
    finally:
        async with AsyncSession(db_engine) as s:
            await reset(s)
            await s.commit()


async def _reserve(
    engine: AsyncEngine, m: MatchedPackage, hold: float = 0, started: asyncio.Event | None = None
) -> Reserved | Refused:
    async with AsyncSession(engine, expire_on_commit=False) as s:
        bind_tenant(s, m.package.company_id)
        pkg = await locked_package(s, m.package.id)
        wanted = Wanted(
            m.order_lines["GY-1L"].id,
            m.invoice_lines["GY-1L"].id,
            m.delivery_lines["GY-1L"].id,
            Decimal("450"),
        )
        got = await reserve(s, pkg, [wanted])
        if started:
            started.set()
        await asyncio.sleep(hold)  # keep the locks while the other one tries
        await s.commit()
        return got


async def _active(engine: AsyncEngine, m: MatchedPackage) -> int:
    async with AsyncSession(engine) as s:
        bind_tenant(s, m.package.company_id)
        q = select(func.count()).select_from(Allocation).where(Allocation.status == "active")
        return int(await s.scalar(q) or 0)


def _refused_over(got: Reserved | Refused, m: MatchedPackage) -> bool:
    return isinstance(got, Refused) and [(v.code, v.line_id) for v in got.violations] == [
        (MatchCode.OVER_ALLOCATION, str(m.delivery_lines["GY-1L"].id))
    ]


async def test_parallel_packages_get_one_reservation(db_engine: AsyncEngine, pair: Pair) -> None:
    first, second = pair
    a, b = await asyncio.gather(_reserve(db_engine, first), _reserve(db_engine, second))
    assert sorted(type(x).__name__ for x in (a, b)) == ["Refused", "Reserved"]
    loser = second if isinstance(b, Refused) else first
    assert _refused_over(b if loser is second else a, loser)
    assert await _active(db_engine, first) == 1


async def test_the_second_waits_for_the_first_commit(db_engine: AsyncEngine, pair: Pair) -> None:
    """Without the ordered line locks the second would read no allocation and also succeed."""
    first, second = pair
    started = asyncio.Event()
    holder = asyncio.create_task(_reserve(db_engine, first, hold=0.3, started=started))
    await started.wait()
    late = await _reserve(db_engine, second)
    assert isinstance(await holder, Reserved)
    assert _refused_over(late, second)
    assert await _active(db_engine, first) == 1
