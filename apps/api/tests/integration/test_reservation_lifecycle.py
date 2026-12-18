"""Reservation lifecycle (B-37c): new version supersedes, reject / cancel release, approval
re-checks under the same locks. Re-applying any step writes nothing new."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.i18n import Msg
from payproof.domain.matching import MatchCode
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Allocation
from payproof.services.linking import locked_package
from payproof.services.package_delete import delete_package
from payproof.services.reservation_lifecycle import finalize, release, supersede_stale
from payproof.services.reservations import Refused, Reserved
from payproof.services.versioning import bump
from tests.integration.factories import MatchedPackage, Tenant, make_matched_package
from tests.integration.test_reservations import rows, run, want

WHY = Msg("sınaq üçün yeni versiya", "new version for the test")


async def statuses(db: AsyncSession, m: MatchedPackage) -> list[tuple[int, str]]:
    return sorted((r.package_version, r.status) for r in await rows(db, m))


async def test_new_version_supersedes_and_links_the_old(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    bind_tenant(db, a.company.id)
    first = await run(db, m, want(m, "450"))
    assert isinstance(first, Reserved)
    await bump(db, await locked_package(db, m.package.id), WHY)
    assert await statuses(db, m) == [(1, "superseded")]
    assert await supersede_stale(db, m.package) == 0  # already done
    second = await run(db, m, want(m, "450"))
    assert isinstance(second, Reserved) and second.created
    assert await statuses(db, m) == [(1, "superseded"), (2, "active")]
    assert first.allocations[0].superseded_by_id == second.allocations[0].id
    again = await run(db, m, want(m, "450"))
    assert isinstance(again, Reserved) and not again.created
    assert len(await rows(db, m)) == 2


async def test_reject_releases_and_frees_the_quantity(db: AsyncSession, a: Tenant) -> None:
    first = await make_matched_package(db, a, note_number="TS-9")
    second = await make_matched_package(db, a, same_order_as=first, note_number="TS-9")
    bind_tenant(db, a.company.id)
    await run(db, first, want(first, "450"))
    assert isinstance(await run(db, second, want(second, "450")), Refused)
    assert await release(db, await locked_package(db, first.package.id)) == 1
    assert await release(db, first.package) == 0  # idempotent
    assert await statuses(db, first) == [(1, "released")]
    assert isinstance(await run(db, second, want(second, "450")), Reserved)


async def test_cancelled_package_releases_its_reservation(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    bind_tenant(db, a.company.id)
    await run(db, m, want(m, "450"))
    await delete_package(db, actor_id=a.user.id, package_id=m.package.id)
    assert await statuses(db, m) == [(1, "released")]


async def test_approval_rechecks_without_writing(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    bind_tenant(db, a.company.id)
    await run(db, m, want(m, "450"))
    ok = await finalize(db, await locked_package(db, m.package.id))
    assert isinstance(ok, Reserved) and not ok.created
    assert len(await rows(db, m)) == 1
    m.delivery_lines["GY-1L"].qty = Decimal("400")  # corrected meanwhile, without a new version
    await db.flush()
    got = await finalize(db, m.package)
    assert isinstance(got, Refused)
    assert [(v.code, v.excess) for v in got.violations] == [
        (MatchCode.OVER_ALLOCATION, Decimal("50"))
    ]
    assert await statuses(db, m) == [(1, "active")]  # a refusal changes nothing


async def test_finalize_ignores_stale_rows(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    bind_tenant(db, a.company.id)
    await run(db, m, want(m, "450"))
    m.package.version = 2  # not yet superseded: finalize must not revive the v1 rows
    await db.flush()
    got = await finalize(db, m.package)
    assert isinstance(got, Reserved) and got.allocations == ()
    assert await statuses(db, m) == [(1, "superseded")]
    q = select(Allocation).where(Allocation.package_id == m.package.id)
    assert len(list(await db.scalars(q))) == 1
