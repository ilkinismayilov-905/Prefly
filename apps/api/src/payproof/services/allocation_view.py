"""Per order line balance of a package (S-37 read model for the split editor, W-37).

ordered / received / previously invoiced / currently allocated are kept apart
(`domain.line_balance`). Received counts the package's current delivery notes that cite the
line's order (any note when only one order is linked); an unread quantity counts as 0, so
`remaining` can only be understated, never overstated. Only counting allocations (active,
current package version, live package) are summed (`domain.allocations.counts`).
"""

import uuid
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.allocations import AllocationEntry, AllocationStatus, counts
from payproof.domain.enums import Currency
from payproof.domain.line_balance import LineBalance
from payproof.domain.money import Money
from payproof.repositories import package_reads as reads
from payproof.repositories.models import (
    Allocation,
    DeliveryNoteLine,
    InvoicePackage,
    Order,
    OrderLine,
)
from payproof.schemas.detail import AllocationLine, AllocationView

_ZERO = Decimal(0)


def _qty(value: Decimal) -> str:
    return f"{value:.3f}"


async def allocation_view(session: AsyncSession, pkg: InvoicePackage) -> AllocationView:
    order_ids = await reads.linked_order_ids(session, pkg)
    orders = {o.id: o for o in await session.scalars(select(Order).where(Order.id.in_(order_ids)))}
    q = select(OrderLine).where(OrderLine.order_id.in_(order_ids))
    lines = sorted(await session.scalars(q), key=lambda li: (order_ids.index(li.order_id), li.id))
    received: dict[tuple[uuid.UUID, str], Decimal] = defaultdict(Decimal)
    notes = await reads.latest_deliveries(session, pkg.id)
    by_po = {o.po_number: o.id for o in orders.values()}
    for note in notes:
        target = order_ids[0] if len(order_ids) == 1 else by_po.get(note.po_ref or "")
        if target is None:
            continue  # cites no linked order: it backs nothing here
        q_dl = select(DeliveryNoteLine).where(DeliveryNoteLine.delivery_note_id == note.id)
        for dl in await session.scalars(q_dl):
            received[(target, dl.product_code)] += dl.qty or _ZERO
    used = select(Allocation, InvoicePackage.version, InvoicePackage.deleted_at).join(
        InvoicePackage, InvoicePackage.id == Allocation.package_id
    )
    used = used.where(
        Allocation.order_line_id.in_([li.id for li in lines]),
        Allocation.status == AllocationStatus.ACTIVE.value,
    )
    mine: dict[uuid.UUID, Decimal] = defaultdict(Decimal)
    others: dict[uuid.UUID, Decimal] = defaultdict(Decimal)
    for a, version, deleted_at in (await session.execute(used)).all():
        entry = AllocationEntry(
            a.qty, a.unit, AllocationStatus(a.status), a.package_version, version,
            deleted_at is not None,
        )  # fmt: skip
        if counts(entry):
            (mine if a.package_id == pkg.id else others)[a.order_line_id] += a.qty
    out = []
    for li in lines:
        o = orders[li.order_id]
        b = LineBalance(
            li.product_code, li.unit, li.qty, received[(o.id, li.product_code)],
            others[li.id], mine[li.id], Money(li.unit_price, Currency(o.currency)),
        )  # fmt: skip
        out.append(
            AllocationLine(
                order_id=o.id, po_number=o.po_number, order_line_id=li.id,
                product_code=li.product_code, unit=li.unit, ordered=_qty(b.ordered),
                received=_qty(b.received), previously_invoiced=_qty(b.previously_invoiced),
                currently_allocated=_qty(b.currently_allocated), remaining=_qty(b.remaining),
            )
        )  # fmt: skip
    return AllocationView(package_version=pkg.version, lines=out)
