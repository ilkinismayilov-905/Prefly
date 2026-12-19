"""S-37: the rules' snapshot reads every linked order and every delivery note."""

import datetime as dt
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    DeliveryNote,
    DeliveryNoteLine,
    Document,
    Order,
    OrderLine,
    PackageOrder,
)
from payproof.services.package_query import load_states
from payproof.services.snapshot_builder import build_snapshot
from tests.integration.factories import Tenant, add, make_matched_package, make_rules, version


async def order(db: AsyncSession, t: Tenant, po: str) -> Order:
    o = Order(company_id=t.company.id, customer_id=t.customer.id, po_number=po,
              currency="AZN", order_date=dt.date(2026, 10, 30))  # fmt: skip
    await add(db, o)
    return o


async def test_snapshot_reads_every_order_and_delivery_note(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)  # order 1000, invoice 500, delivery 450 of GY-1L
    await make_rules(db, a)
    extra = await order(db, a, "PO-SPLIT-2")
    line = OrderLine(company_id=a.company.id, order_id=extra.id, product_code="GY-1L",
                     qty=Decimal("200"), unit="ədəd", unit_price=Decimal("8.00"))  # fmt: skip
    link = PackageOrder(company_id=a.company.id, package_id=m.package.id, order_id=extra.id)
    doc = Document(company_id=a.company.id, package_id=m.package.id, type="delivery")
    await add(db, line, link, doc)
    v = version(doc, a)
    await add(db, v)
    note = DeliveryNote(company_id=a.company.id, document_version_id=v.id, note_number="TS-2")
    await add(db, note)
    await add(db, DeliveryNoteLine(company_id=a.company.id, delivery_note_id=note.id,
                                   product_code="GY-1L", qty=Decimal("50")))  # fmt: skip
    bind_tenant(db, a.company.id)
    [state] = await load_states(db, [m.package.id])
    snap = await build_snapshot(db, state)
    assert snap is not None and snap.order is not None and snap.delivery is not None
    assert [(li.code, li.qty) for li in snap.order.lines] == [("GY-1L", Decimal("1200"))]
    assert [(li.code, li.qty) for li in snap.delivery.lines] == [("GY-1L", Decimal("500"))]
