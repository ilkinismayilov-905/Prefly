"""S-37 allocation read model: quantities per order line kept apart, Decimal-exact."""

from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Allocation
from payproof.services.allocation_view import allocation_view
from tests.integration.factories import MatchedPackage, Tenant, add, make_matched_package


def alloc(m: MatchedPackage, qty: str, version: int = 1) -> Allocation:
    return Allocation(
        company_id=m.package.company_id, package_id=m.package.id, package_version=version,
        order_line_id=m.order_lines["GY-1L"].id, invoice_line_id=m.invoice_lines["GY-1L"].id,
        delivery_line_id=m.delivery_lines["GY-1L"].id, qty=Decimal(qty), unit="ədəd",
    )  # fmt: skip


async def test_line_balance_of_a_shared_order(db: AsyncSession, a: Tenant) -> None:
    first = await make_matched_package(db, a)  # order 1000, invoice 500, delivery 450
    second = await make_matched_package(db, a, same_order_as=first)
    await add(db, alloc(first, "100.125"), alloc(second, "200.5"))
    bind_tenant(db, a.company.id)
    [line] = (await allocation_view(db, second.package)).lines
    assert line.po_number.startswith("PO-") and line.order_line_id == first.order_lines["GY-1L"].id
    got = (line.ordered, line.received, line.previously_invoiced, line.currently_allocated)
    assert got == ("1000.000", "450.000", "100.125", "200.500")
    assert line.remaining == "149.375"  # min(1000, 450) − 100.125 − 200.5


async def test_stale_and_released_rows_do_not_count(db: AsyncSession, a: Tenant) -> None:
    first = await make_matched_package(db, a)
    second = await make_matched_package(db, a, same_order_as=first)
    released = alloc(first, "400")
    released.status = "released"
    first.package.version = 2  # the version-1 row below is stale
    await add(db, released, alloc(first, "300", version=1))
    bind_tenant(db, a.company.id)
    [line] = (await allocation_view(db, second.package)).lines
    assert (line.previously_invoiced, line.remaining) == ("0.000", "450.000")


async def test_package_without_order_has_no_lines(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    m.package.order_id, m.package.link_method = None, None
    await db.flush()
    bind_tenant(db, a.company.id)
    assert (await allocation_view(db, m.package)).lines == []
