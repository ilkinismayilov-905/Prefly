from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import Allocation
from tests.integration.factories import MatchedPackage as Lines
from tests.integration.factories import Tenant, add, add_fails
from tests.integration.factories import make_matched_package as make_lines


def alloc(lines: Lines, /, **over: object) -> Allocation:
    fields: dict[str, object] = {
        "package_id": lines.package.id,
        "package_version": 1,
        "order_line_id": lines.order_lines["GY-1L"].id,
        "delivery_line_id": lines.delivery_lines["GY-1L"].id,
        "invoice_line_id": lines.invoice_lines["GY-1L"].id,
        "qty": Decimal("450.000"),
        "unit": "ədəd",
    }
    fields.update(over)
    return Allocation(company_id=lines.package.company_id, **fields)


async def test_allocation_keeps_exact_quantity(db: AsyncSession, a: Tenant) -> None:
    lines = await make_lines(db, a)
    row = alloc(lines, qty=Decimal("0.001"))
    await add(db, row)
    sql = text("SELECT qty, status FROM allocations WHERE id = :i")
    got = (await db.execute(sql, {"i": row.id})).one()
    assert got.qty == Decimal("0.001") and isinstance(got.qty, Decimal)
    assert got.status == "active"


async def test_quantity_must_be_positive(db: AsyncSession, a: Tenant) -> None:
    lines = await make_lines(db, a)
    await add_fails(db, alloc(lines, qty=Decimal("0")))
    await add_fails(db, alloc(lines, qty=Decimal("-1")))


async def test_package_version_and_status_checked(db: AsyncSession, a: Tenant) -> None:
    lines = await make_lines(db, a)
    await add_fails(db, alloc(lines, package_version=0))
    await add_fails(db, alloc(lines, status="cancelled_typo"))


async def test_one_active_allocation_per_line_triple(db: AsyncSession, a: Tenant) -> None:
    lines = await make_lines(db, a)
    await add(db, alloc(lines))
    await add_fails(db, alloc(lines))
    await add(db, alloc(lines, status="released"))  # history may repeat


async def test_one_active_allocation_without_delivery(db: AsyncSession, a: Tenant) -> None:
    lines = await make_lines(db, a)
    await add(db, alloc(lines, delivery_line_id=None))
    await add_fails(db, alloc(lines, delivery_line_id=None))


async def test_superseded_points_at_replacement(db: AsyncSession, a: Tenant) -> None:
    lines = await make_lines(db, a)
    new = alloc(lines, package_version=2)
    await add(db, new)
    await add(db, alloc(lines, status="superseded", superseded_by_id=new.id))
    await add_fails(db, alloc(lines, status="released", superseded_by_id=new.id))


async def test_lines_must_be_same_tenant(db: AsyncSession, a: Tenant, b: Tenant) -> None:
    mine, theirs = await make_lines(db, a), await make_lines(db, b)
    await add_fails(db, alloc(mine, order_line_id=theirs.order_lines["GY-1L"].id))
    await add_fails(db, alloc(mine, delivery_line_id=theirs.delivery_lines["GY-1L"].id))
    await add_fails(db, alloc(mine, invoice_line_id=theirs.invoice_lines["GY-1L"].id))
    await add_fails(db, alloc(mine, package_id=theirs.package.id))
