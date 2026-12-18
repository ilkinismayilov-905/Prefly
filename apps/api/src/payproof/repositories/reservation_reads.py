"""Reads and row locks behind `services.reservations` (B-37c). ORM only, so the tenant hook
scopes every query; a line of another company is simply not found."""

import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.allocations import AllocationEntry, AllocationStatus, counts
from payproof.repositories.models import (
    Allocation,
    DeliveryNote,
    DeliveryNoteLine,
    Document,
    DocumentVersion,
    ExtractedInvoice,
    ExtractedInvoiceLine,
    InvoicePackage,
    OrderLine,
)
from payproof.repositories.package_reads import latest

GroupKey = object  # (note number, product code), or the line id of a note without a number


async def lock(session: AsyncSession, model: Any, ids: set[uuid.UUID]) -> list[Any]:
    """SELECT … FOR UPDATE sorted by id: every caller takes the locks in the same order."""
    if not ids:
        return []
    q = select(model).where(model.id.in_(ids)).order_by(model.id).with_for_update()
    return list(await session.scalars(q.execution_options(populate_existing=True)))


async def scope(session: AsyncSession, pkg: InvoicePackage) -> frozenset[str]:
    """Lines of the newest version of each package document, and of the linked order."""
    q = (
        select(Document.id, DocumentVersion.version_no, DocumentVersion.id)
        .join(DocumentVersion, DocumentVersion.document_id == Document.id)
        .where(Document.package_id == pkg.id)
    )
    versions = list(latest((d, no, v) for d, no, v in (await session.execute(q)).all()).values())
    invoice = (
        select(ExtractedInvoiceLine.id)
        .join(ExtractedInvoice, ExtractedInvoice.id == ExtractedInvoiceLine.extracted_invoice_id)
        .where(ExtractedInvoice.document_version_id.in_(versions))
    )
    delivery = (
        select(DeliveryNoteLine.id)
        .join(DeliveryNote, DeliveryNote.id == DeliveryNoteLine.delivery_note_id)
        .where(DeliveryNote.document_version_id.in_(versions))
    )
    ids = [*await session.scalars(invoice), *await session.scalars(delivery)]
    if pkg.order_id is not None:
        ids += await session.scalars(select(OrderLine.id).where(OrderLine.order_id == pkg.order_id))
    return frozenset(str(i) for i in ids)


async def delivery_groups(
    session: AsyncSession, pkg: InvoicePackage, ids: set[uuid.UUID]
) -> dict[uuid.UUID, GroupKey]:
    """Group of each wanted delivery line, plus its copies in the customer's packages: the
    same note uploaded twice delivers its quantity once."""
    q = select(DeliveryNoteLine.id, DeliveryNote.note_number, DeliveryNoteLine.product_code).join(
        DeliveryNote, DeliveryNote.id == DeliveryNoteLine.delivery_note_id
    )
    wanted = (await session.execute(q.where(DeliveryNoteLine.id.in_(ids)))).all()
    groups: dict[uuid.UUID, GroupKey] = {i: i for i, note, _ in wanted if note is None}
    keys = {(note, code) for _, note, code in wanted if note is not None}
    if keys:
        copies = (
            q.join(DocumentVersion, DocumentVersion.id == DeliveryNote.document_version_id)
            .join(Document, Document.id == DocumentVersion.document_id)
            .join(InvoicePackage, InvoicePackage.id == Document.package_id)
            .where(
                InvoicePackage.customer_id == pkg.customer_id,
                tuple_(DeliveryNote.note_number, DeliveryNoteLine.product_code).in_(keys),
            )
        )
        groups |= {i: (note, code) for i, note, code in (await session.execute(copies)).all()}
    return groups


async def used_elsewhere(
    session: AsyncSession,
    pkg: InvoicePackage,
    lines: set[uuid.UUID],
    groups: dict[uuid.UUID, GroupKey],
) -> dict[GroupKey, Decimal]:
    """Quantity other packages' counting allocations use, per order/invoice line id and per
    delivery group. Call it only while holding the line locks."""
    q = (
        select(Allocation, InvoicePackage.version, InvoicePackage.deleted_at)
        .join(InvoicePackage, InvoicePackage.id == Allocation.package_id)
        .where(
            Allocation.package_id != pkg.id,
            Allocation.status == AllocationStatus.ACTIVE.value,
            Allocation.order_line_id.in_(lines)
            | Allocation.invoice_line_id.in_(lines)
            | Allocation.delivery_line_id.in_(groups),
        )
    )
    used: dict[GroupKey, Decimal] = {}
    for a, version, deleted_at in (await session.execute(q)).all():
        status = AllocationStatus(a.status)
        entry = AllocationEntry(
            a.qty, a.unit, status, a.package_version, version, deleted_at is not None
        )
        if not counts(entry):
            continue
        group = groups.get(a.delivery_line_id) if a.delivery_line_id else None
        for key in (a.order_line_id, a.invoice_line_id, group):
            if key is not None:
                used[key] = used.get(key, Decimal(0)) + a.qty
    return used
