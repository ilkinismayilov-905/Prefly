"""Migration 0023 backfill: legacy one-invoice packages get allocations, exactly once."""

import datetime as dt
import importlib.util
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import (
    Allocation,
    ExtractedInvoice,
    ExtractedInvoiceLine,
)
from tests.integration.factories import (
    MatchedPackage,
    Tenant,
    add,
    make_matched_package,
    version,
)

MIGRATION = Path(__file__).parents[2] / "migrations/versions/0023_allocations.py"


def _migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0023", MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BACKFILL = _migration().BACKFILL


async def backfill(db: AsyncSession) -> None:
    await db.execute(BACKFILL)


async def rows(db: AsyncSession, m: MatchedPackage) -> list[Any]:
    sql = text(
        "SELECT company_id, package_version, order_line_id, delivery_line_id, invoice_line_id,"
        " qty, unit, status FROM allocations WHERE package_id = :p ORDER BY qty, unit"
    )
    return list((await db.execute(sql, {"p": m.package.id})).all())


async def test_linked_package_gets_one_allocation_per_line(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a, codes=("GY-1L", "DY-5"))
    await backfill(db)
    await backfill(db)  # idempotent: a second run adds nothing
    got = await rows(db, m)
    assert len(got) == 2
    for code in ("GY-1L", "DY-5"):
        row = next(r for r in got if r.invoice_line_id == m.invoice_lines[code].id)
        assert row.order_line_id == m.order_lines[code].id
        assert row.delivery_line_id == m.delivery_lines[code].id
        assert row.qty == Decimal("500.000") and isinstance(row.qty, Decimal)
        assert (row.unit, row.status, row.package_version) == ("ədəd", "active", 1)
        assert row.company_id == a.company.id


async def test_package_without_delivery_allocates_once(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a, with_delivery=False)
    await backfill(db)
    await backfill(db)  # NULL delivery line must not defeat the duplicate check
    got = await rows(db, m)
    assert len(got) == 1 and got[0].delivery_line_id is None


async def test_only_the_latest_invoice_version_counts(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    v2 = version(m.invoice_document, a, 2, package_version_at_upload=2)
    await add(db, v2)
    invoice = ExtractedInvoice(company_id=a.company.id, document_version_id=v2.id)
    await add(db, invoice)
    line = ExtractedInvoiceLine(
        company_id=a.company.id,
        extracted_invoice_id=invoice.id,
        product_code="GY-1L",
        qty=Decimal("450"),
        unit="ədəd",
        unit_price=Decimal("8.00"),
    )
    await add(db, line)
    await backfill(db)
    assert [(r.invoice_line_id, r.qty) for r in await rows(db, m)] == [(line.id, Decimal("450"))]


async def test_unit_is_never_converted(db: AsyncSession, a: Tenant) -> None:
    other_unit = await make_matched_package(db, a, invoice_unit="kq")
    no_unit = await make_matched_package(db, a, invoice_unit=None)
    await backfill(db)
    assert await rows(db, other_unit) == []  # left for matching (B-37b) to flag
    assert [r.unit for r in await rows(db, no_unit)] == ["ədəd"]  # the order states it


async def test_unlinked_and_deleted_packages_are_skipped(db: AsyncSession, a: Tenant) -> None:
    unlinked = await make_matched_package(db, a)
    unlinked.package.order_id = None
    unlinked.package.link_method = None
    deleted = await make_matched_package(db, a)
    deleted.package.deleted_at = dt.datetime(2026, 12, 1, tzinfo=dt.UTC)
    await db.flush()
    await backfill(db)
    assert await rows(db, unlinked) == [] and await rows(db, deleted) == []


async def test_released_allocation_is_not_recreated(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)
    code = "GY-1L"
    released = Allocation(
        company_id=a.company.id,
        package_id=m.package.id,
        package_version=1,
        order_line_id=m.order_lines[code].id,
        delivery_line_id=m.delivery_lines[code].id,
        invoice_line_id=m.invoice_lines[code].id,
        qty=Decimal("500"),
        unit="ədəd",
        status="released",
    )
    await add(db, released)
    await backfill(db)
    assert [r.status for r in await rows(db, m)] == ["released"]


async def test_each_tenant_keeps_its_own_rows(db: AsyncSession, a: Tenant, b: Tenant) -> None:
    ma, mb = await make_matched_package(db, a), await make_matched_package(db, b)
    await backfill(db)
    assert [r.company_id for r in await rows(db, ma)] == [a.company.id]
    assert [r.company_id for r in await rows(db, mb)] == [b.company.id]
