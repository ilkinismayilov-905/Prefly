"""Order and delivery quantity reserved by a package (B-37c): ORM rows in, B-37b checks out.

Concurrency: the caller holds the package row lock (`linking.locked_package`); `reserve` then
locks every affected line FOR UPDATE in one global order — order lines, delivery lines (with
their copies in other packages), invoice lines, each sorted by id — so parallel packages
queue up instead of deadlocking, and it reads what other packages use only once it holds the
locks (READ COMMITTED: it sees the commit of whoever went first). Delivery lines carry no
unit: theirs is the paired order line's, never converted. Business problems come back as
`Refused`; nothing is written then.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.allocation_checks import (
    LineRef,
    PackageScope,
    ProposedAllocation,
    check_allocations,
)
from payproof.domain.allocations import AllocationStatus
from payproof.domain.enums import Currency
from payproof.domain.matching import Violation
from payproof.repositories import reservation_reads as rr
from payproof.repositories.models import (
    Allocation,
    DeliveryNote,
    DeliveryNoteLine,
    ExtractedInvoiceLine,
    InvoicePackage,
    Order,
    OrderLine,
)

Triple = tuple[uuid.UUID, uuid.UUID, uuid.UUID | None]  # order, invoice, delivery line


@dataclass(frozen=True)
class Wanted:
    order_line_id: uuid.UUID
    invoice_line_id: uuid.UUID
    delivery_line_id: uuid.UUID | None
    qty: Decimal

    @property
    def triple(self) -> Triple:
        return (self.order_line_id, self.invoice_line_id, self.delivery_line_id)


@dataclass(frozen=True)
class Reserved:
    allocations: tuple[Allocation, ...]
    created: bool  # False: exactly this reservation already stood (nothing written)


@dataclass(frozen=True)
class Refused:
    violations: tuple[Violation, ...]


def _ref(li: OrderLine | ExtractedInvoiceLine | DeliveryNoteLine, unit: str | None,
         buyer: uuid.UUID | None, currency: str | None) -> LineRef:  # fmt: skip
    cur = Currency(currency) if currency else None
    return LineRef(str(li.id), li.product_code, unit, li.qty, str(buyer) if buyer else None, cur)


async def reserve(
    session: AsyncSession, pkg: InvoicePackage, wanted: Sequence[Wanted]
) -> Reserved | Refused:
    """Reserve `wanted` for the package's current version, replacing what it reserved before."""
    if len({w.triple for w in wanted}) != len(wanted):
        raise ValueError("one allocation per (order, invoice, delivery) line triple")
    order_ids = {w.order_line_id for w in wanted}
    invoice_ids = {w.invoice_line_id for w in wanted}
    delivery_ids = {w.delivery_line_id for w in wanted if w.delivery_line_id}
    groups = await rr.delivery_groups(session, pkg, delivery_ids)
    order_lines: list[OrderLine] = await rr.lock(session, OrderLine, order_ids)
    delivery_lines: list[DeliveryNoteLine] = await rr.lock(session, DeliveryNoteLine, set(groups))
    invoice_lines: list[ExtractedInvoiceLine] = await rr.lock(
        session, ExtractedInvoiceLine, invoice_ids
    )
    used = await rr.used_elsewhere(session, pkg, order_ids | invoice_ids, groups)

    orders = {li.order_id for li in order_lines}
    order_of = {o.id: o for o in await session.scalars(select(Order).where(Order.id.in_(orders)))}
    note_ids = {li.delivery_note_id for li in delivery_lines}
    notes = select(DeliveryNote.id, DeliveryNote.customer_id).where(DeliveryNote.id.in_(note_ids))
    buyer_of = {n: buyer for n, buyer in (await session.execute(notes)).all()}
    unit_of = {li.id: li.unit for li in order_lines}
    lines: dict[str, LineRef] = {}
    for o_li in order_lines:
        o = order_of[o_li.order_id]
        lines[str(o_li.id)] = _ref(o_li, o_li.unit, o.customer_id, o.currency)
    for i_li in invoice_lines:  # the invoice currency as the snapshot reads it
        lines[str(i_li.id)] = _ref(i_li, i_li.unit, pkg.customer_id, pkg.currency)
    paired: dict[uuid.UUID, str | None] = {}  # delivery line → unit of its first order line
    for w in sorted(wanted, key=lambda w: w.order_line_id):
        if w.delivery_line_id:
            paired.setdefault(w.delivery_line_id, unit_of.get(w.order_line_id))
    for d_li in delivery_lines:
        if d_li.id in paired:
            lines[str(d_li.id)] = _ref(d_li, paired[d_li.id], buyer_of[d_li.delivery_note_id], None)

    elsewhere = {str(k): q for k, q in used.items() if k in unit_of or k in invoice_ids}
    elsewhere |= {str(d): used.get(groups[d], Decimal(0)) for d in paired if d in groups}
    proposals = [
        ProposedAllocation(
            str(pkg.id), str(w.order_line_id), str(w.invoice_line_id),
            str(w.delivery_line_id) if w.delivery_line_id else None, w.qty,
            unit_of.get(w.order_line_id),
        )
        for w in wanted
    ]  # fmt: skip
    scope = PackageScope(str(pkg.id), await rr.scope(session, pkg))
    violations = check_allocations(scope, proposals, lines, elsewhere)
    if violations:
        return Refused(tuple(violations))
    return await _write(session, pkg, wanted, unit_of)


async def _write(
    session: AsyncSession,
    pkg: InvoicePackage,
    wanted: Sequence[Wanted],
    unit_of: dict[uuid.UUID, str | None],
) -> Reserved:
    q = select(Allocation).where(
        Allocation.package_id == pkg.id, Allocation.status == AllocationStatus.ACTIVE.value
    )
    active = list(await session.scalars(q))
    same = {(a.order_line_id, a.invoice_line_id, a.delivery_line_id, a.qty) for a in active}
    if all(a.package_version == pkg.version for a in active) and same == {
        (*w.triple, w.qty) for w in wanted
    }:
        return Reserved(tuple(active), created=False)
    for a in active:
        stale = a.package_version < pkg.version
        a.status = (AllocationStatus.SUPERSEDED if stale else AllocationStatus.RELEASED).value
    await session.flush()  # free the partial unique index on active line triples
    new = [
        Allocation(
            company_id=pkg.company_id, package_id=pkg.id, package_version=pkg.version,
            order_line_id=w.order_line_id, invoice_line_id=w.invoice_line_id,
            delivery_line_id=w.delivery_line_id, qty=w.qty, unit=unit_of.get(w.order_line_id),
        )
        for w in wanted
    ]  # fmt: skip
    session.add_all(new)
    await session.flush()
    replaced = select(Allocation).where(
        Allocation.package_id == pkg.id,
        Allocation.status == AllocationStatus.SUPERSEDED.value,
        Allocation.superseded_by_id.is_(None),
    )
    by_triple = {(a.order_line_id, a.invoice_line_id, a.delivery_line_id): a for a in new}
    for old in await session.scalars(replaced):  # history: which row took over
        successor = by_triple.get((old.order_line_id, old.invoice_line_id, old.delivery_line_id))
        old.superseded_by_id = successor.id if successor else None
    await session.flush()
    return Reserved(tuple(new), created=True)
