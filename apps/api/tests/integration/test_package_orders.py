"""S-37: a package links several orders and several order/delivery documents, tenant-safe."""

import datetime as dt
import importlib.util
from pathlib import Path

from sqlalchemy import TextClause, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    Document,
    Order,
    PackageOrder,
)
from payproof.repositories.package_reads import linked_order_ids
from payproof.services.linking import confirm_link
from tests.integration.factories import (
    Tenant,
    add,
    add_fails,
    make_matched_package,
)

MIGRATION = Path(__file__).parents[2] / "migrations/versions/0024_package_orders.py"


def _backfill() -> TextClause:
    spec = importlib.util.spec_from_file_location("migration_0024", MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    clause: TextClause = module.BACKFILL
    return clause


async def order(db: AsyncSession, t: Tenant, po: str, currency: str = "AZN") -> Order:
    o = Order(
        company_id=t.company.id,
        customer_id=t.customer.id,
        po_number=po,
        currency=currency,
        order_date=dt.date(2026, 10, 30),
    )
    await add(db, o)
    return o


async def test_backfill_links_the_legacy_order_once(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    await db.execute(_backfill())
    await db.execute(_backfill())
    sql = text("SELECT order_id, company_id FROM package_orders WHERE package_id = :p")
    got = (await db.execute(sql, {"p": m.package.id})).all()
    assert [(r.order_id, r.company_id) for r in got] == [(m.package.order_id, a.company.id)]


async def test_linked_orders_put_the_primary_first(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    bind_tenant(db, a.company.id)
    assert await linked_order_ids(db, m.package) == [m.package.order_id]  # no row yet
    extra = await order(db, a, "PO-EXTRA-1")
    row = PackageOrder(company_id=a.company.id, package_id=m.package.id, order_id=extra.id)
    await add(db, row)
    assert await linked_order_ids(db, m.package) == [m.package.order_id, extra.id]
    await add_fails(
        db, PackageOrder(company_id=a.company.id, package_id=m.package.id, order_id=extra.id)
    )


async def test_another_tenants_order_cannot_be_linked(
    db: AsyncSession, a: Tenant, b: Tenant
) -> None:
    m = await make_matched_package(db, a)
    foreign = await order(db, b, "PO-FOREIGN")
    await add_fails(
        db, PackageOrder(company_id=a.company.id, package_id=m.package.id, order_id=foreign.id)
    )
    await add_fails(
        db, PackageOrder(company_id=b.company.id, package_id=m.package.id, order_id=foreign.id)
    )


async def test_several_delivery_documents_but_one_invoice(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    pid, cid = m.package.id, a.company.id
    await add(db, Document(company_id=cid, package_id=pid, type="delivery"))
    await add(db, Document(company_id=cid, package_id=pid, type="order"))
    await add(db, Document(company_id=cid, package_id=pid, type="order"))
    await add_fails(db, Document(company_id=cid, package_id=pid, type="invoice"))


async def test_confirming_another_order_replaces_the_primary_row(
    db: AsyncSession, a: Tenant
) -> None:
    m = await make_matched_package(db, a)
    bind_tenant(db, a.company.id)
    other = await order(db, a, "PO-OTHER")
    await confirm_link(
        db,
        actor_id=a.user.id,
        package_id=m.package.id,
        order_id=other.id,
        expected_version=m.package.version,
    )
    rows = await db.scalars(select(PackageOrder).where(PackageOrder.package_id == m.package.id))
    assert [(r.order_id, r.linked_by) for r in rows] == [(other.id, a.user.id)]
    assert await linked_order_ids(db, m.package) == [other.id]


async def test_without_a_primary_order_no_row_links_anything(db: AsyncSession, a: Tenant) -> None:
    """Regression: the package row gates the link; a `package_orders` row alone (stale
    package in memory, or a stray row) never makes the snapshot see an order."""
    m = await make_matched_package(db, a)
    stray = PackageOrder(
        company_id=a.company.id, package_id=m.package.id, order_id=m.package.order_id
    )
    await add(db, stray)
    m.package.order_id, m.package.link_method = None, None
    await db.flush()
    bind_tenant(db, a.company.id)
    assert await linked_order_ids(db, m.package) == []
