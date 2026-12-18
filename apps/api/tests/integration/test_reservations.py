"""Reservations of order / delivery quantity by a package (B-37c), on the rolled-back session."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.matching import MatchCode
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Allocation
from payproof.services.linking import locked_package
from payproof.services.reservations import Refused, Reserved, Wanted, reserve
from tests.integration.factories import MatchedPackage, Tenant, make_matched_package


def want(m: MatchedPackage, qty: str, *, delivery: bool = True, code: str = "GY-1L") -> Wanted:
    return Wanted(
        order_line_id=m.order_lines[code].id,
        invoice_line_id=m.invoice_lines[code].id,
        delivery_line_id=m.delivery_lines[code].id if delivery else None,
        qty=Decimal(qty),
    )


async def run(db: AsyncSession, m: MatchedPackage, *wanted: Wanted) -> Reserved | Refused:
    pkg = await locked_package(db, m.package.id)
    return await reserve(db, pkg, list(wanted))


async def rows(db: AsyncSession, m: MatchedPackage) -> list[Allocation]:
    q = select(Allocation).where(Allocation.package_id == m.package.id).order_by(Allocation.qty)
    return list(await db.scalars(q))


async def test_reserves_with_the_order_line_unit(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a, invoice_unit="ədəd")
    bind_tenant(db, a.company.id)
    got = await run(db, m, want(m, "450"))
    assert isinstance(got, Reserved) and got.created
    [row] = await rows(db, m)
    assert (row.qty, row.unit, row.status, row.package_version) == (
        Decimal("450"), "ədəd", "active", 1,
    )  # fmt: skip
    assert row.delivery_line_id == m.delivery_lines["GY-1L"].id


async def test_same_reservation_again_creates_nothing(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    bind_tenant(db, a.company.id)
    first = await run(db, m, want(m, "450"))
    again = await run(db, m, want(m, "450.000"))
    assert isinstance(first, Reserved) and isinstance(again, Reserved)
    assert not again.created and [r.id for r in again.allocations] == [first.allocations[0].id]
    assert len(await rows(db, m)) == 1


async def test_changed_reservation_releases_the_old_one(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    bind_tenant(db, a.company.id)
    await run(db, m, want(m, "450"))
    got = await run(db, m, want(m, "400"))
    assert isinstance(got, Reserved) and got.created
    assert [(r.qty, r.status) for r in await rows(db, m)] == [
        (Decimal("400"), "active"), (Decimal("450"), "released"),
    ]  # fmt: skip


async def test_more_than_delivered_is_refused(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    bind_tenant(db, a.company.id)
    got = await run(db, m, want(m, "500"))
    assert isinstance(got, Refused)
    [v] = got.violations
    assert (v.code, v.line_id, v.excess, v.unit) == (
        MatchCode.OVER_ALLOCATION, str(m.delivery_lines["GY-1L"].id), Decimal("50"), "ədəd",
    )  # fmt: skip
    assert await rows(db, m) == []


async def test_a_copy_of_a_used_delivery_note_is_refused(db: AsyncSession, a: Tenant) -> None:
    first = await make_matched_package(db, a, note_number="TS-77")
    second = await make_matched_package(db, a, same_order_as=first, note_number="TS-77")
    other = await make_matched_package(db, a, same_order_as=first, note_number="TS-78")
    bind_tenant(db, a.company.id)
    assert isinstance(await run(db, first, want(first, "450")), Reserved)
    got = await run(db, second, want(second, "450"))
    assert isinstance(got, Refused)
    [v] = got.violations
    assert (v.code, v.line_id, v.excess) == (
        MatchCode.OVER_ALLOCATION, str(second.delivery_lines["GY-1L"].id), Decimal("450"),
    )  # fmt: skip
    assert isinstance(await run(db, other, want(other, "100")), Reserved)  # another note


async def test_order_quantity_is_shared_by_its_invoices(db: AsyncSession, a: Tenant) -> None:
    p1 = await make_matched_package(db, a, with_delivery=False)
    p2 = await make_matched_package(db, a, same_order_as=p1, with_delivery=False)
    p3 = await make_matched_package(db, a, same_order_as=p1, with_delivery=False)
    bind_tenant(db, a.company.id)
    assert isinstance(await run(db, p1, want(p1, "500", delivery=False)), Reserved)
    assert isinstance(await run(db, p2, want(p2, "500", delivery=False)), Reserved)
    got = await run(db, p3, want(p3, "0.001", delivery=False))
    assert isinstance(got, Refused)
    assert [(v.code, v.line_id, v.excess) for v in got.violations] == [
        (MatchCode.OVER_ALLOCATION, str(p1.order_lines["GY-1L"].id), Decimal("0.001")),
    ]


async def test_stale_versions_of_other_packages_do_not_count(db: AsyncSession, a: Tenant) -> None:
    p1 = await make_matched_package(db, a, with_delivery=False)
    p2 = await make_matched_package(db, a, same_order_as=p1, with_delivery=False)
    p3 = await make_matched_package(db, a, same_order_as=p1, with_delivery=False)
    bind_tenant(db, a.company.id)
    await run(db, p1, want(p1, "500", delivery=False))
    await run(db, p2, want(p2, "500", delivery=False))
    assert isinstance(await run(db, p3, want(p3, "500", delivery=False)), Refused)
    p1.package.version = 2  # its v1 rows no longer use quantity, even before supersede
    await db.flush()
    assert isinstance(await run(db, p3, want(p3, "500", delivery=False)), Reserved)


async def test_unread_delivery_quantity_is_unknown(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    m.delivery_lines["GY-1L"].qty = None
    await db.flush()
    bind_tenant(db, a.company.id)
    got = await run(db, m, want(m, "1"))
    assert isinstance(got, Refused)
    assert [v.code for v in got.violations] == [MatchCode.QTY_UNKNOWN]


async def test_another_tenants_line_is_not_in_package(
    db: AsyncSession, a: Tenant, b: Tenant
) -> None:
    mine, theirs = await make_matched_package(db, a), await make_matched_package(db, b)
    bind_tenant(db, a.company.id)
    stolen = Wanted(
        mine.order_lines["GY-1L"].id,
        mine.invoice_lines["GY-1L"].id,
        theirs.delivery_lines["GY-1L"].id,
        Decimal("1"),
    )
    got = await run(db, mine, stolen)
    assert isinstance(got, Refused)
    assert [v.code for v in got.violations] == [MatchCode.LINE_NOT_IN_PACKAGE]
    assert await rows(db, mine) == []
