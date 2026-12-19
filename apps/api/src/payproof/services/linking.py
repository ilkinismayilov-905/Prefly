"""Order link: confirmed by a person (an AI suggestion never links on its own), or linked
automatically when the invoice carries the exact PO of the same customer."""

import uuid
from typing import Literal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput, NotFound, PackageNotReady, stale_package
from payproof.core.i18n import Msg
from payproof.repositories import package_reads as reads
from payproof.repositories.models import InvoicePackage, Order, PackageOrder
from payproof.services import matching
from payproof.services.audit import record
from payproof.services.validation import revalidate
from payproof.services.versioning import bump

REASON = Msg("sifariş əlaqəsi dəyişdi", "the order link changed")


async def locked_package(session: AsyncSession, package_id: uuid.UUID) -> InvoicePackage:
    pkg = await session.scalar(
        select(InvoicePackage)
        .where(InvoicePackage.id == package_id, InvoicePackage.deleted_at.is_(None))
        .with_for_update()  # changes to one package run one after another
    )
    if pkg is None:
        raise NotFound  # also another company's package
    return pkg


async def link_order(
    session: AsyncSession, pkg: InvoicePackage, order: Order, linked_by: uuid.UUID | None
) -> None:
    """Add `order` to the package's orders (S-37); linking it twice keeps one row."""
    exists = select(PackageOrder.id).where(
        PackageOrder.package_id == pkg.id, PackageOrder.order_id == order.id
    )
    if await session.scalar(exists) is None:
        session.add(
            PackageOrder(
                company_id=pkg.company_id, package_id=pkg.id, order_id=order.id, linked_by=linked_by
            )
        )
        await session.flush()


async def unlink_order(session: AsyncSession, pkg: InvoicePackage, order_id: uuid.UUID) -> None:
    await session.execute(
        delete(PackageOrder).where(
            PackageOrder.package_id == pkg.id, PackageOrder.order_id == order_id
        )
    )


async def _set_primary(
    session: AsyncSession, pkg: InvoicePackage, order: Order, method: str, by: uuid.UUID | None
) -> None:
    if pkg.order_id is not None:
        await unlink_order(session, pkg, pkg.order_id)  # replaced, not added
    pkg.order_id, pkg.link_method, pkg.link_confirmed_by = order.id, method, by
    await link_order(session, pkg, order, by)


async def after_extraction(session: AsyncSession, pkg: InvoicePackage) -> None:
    """New fields are in: link the exact PO if there is one, then re-validate. Part of the
    upload that already bumped the version, so no second bump here."""
    if pkg.order_id is None:
        invoices, _ = await reads.invoices(session, [pkg.id])
        inv = invoices.get(pkg.id)
        if order := await matching.exact_order(session, pkg, inv.po_ref if inv else None):
            await _set_primary(session, pkg, order, "exact_id", None)
            await record(
                session,
                actor_id=None,
                action="link.exact_match",
                message=f"{order.po_number} · üsul: dəqiq PO uyğunluğu · paket v{pkg.version}",
                object_type="order_link",
                object_id=order.id,
                package=pkg,
            )
    await revalidate(session, pkg)


Mode = Literal["replace", "add", "remove"]
ACTION = {
    "replace": ("link.confirmed", "insan təsdiqi"),
    "add": ("link.order_added", "əlavə sifariş"),
    "remove": ("link.order_removed", "sifariş çıxarıldı"),
}


async def confirm_link(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    package_id: uuid.UUID,
    order_id: uuid.UUID,
    expected_version: int,
    mode: Mode = "replace",
) -> None:
    """Write → version bump (approval invalidated) → audit → re-validation, one transaction.
    `replace` sets the primary order; `add` / `remove` change the other linked orders (S-37).
    A request that is already true changes nothing (a retry is safe)."""
    pkg = await locked_package(session, package_id)
    linked = await reads.linked_order_ids(session, pkg)
    if (
        (pkg.order_id == order_id)
        if mode == "replace"
        else ((order_id in linked) == (mode == "add"))
    ):
        return
    if pkg.processing:
        raise PackageNotReady(details={"status": "PROCESSING"})
    if expected_version != pkg.version:
        raise Conflict(
            stale_package(pkg.version),
            {"current_version": pkg.version, "expected_version": expected_version},
        )
    order = await session.scalar(select(Order).where(Order.id == order_id))
    if order is None or order.customer_id != pkg.customer_id:
        raise InvalidInput(
            Msg(
                "Bu sifariş paketin müştərisinə aid deyil.",
                "This order does not belong to the package's customer.",
            ),
            {"fields": {"order_id": "naməlum"}},
        )
    if mode == "remove" and order_id == pkg.order_id:
        raise InvalidInput(
            Msg(
                "Əsas sifariş çıxarılmır — onu başqa sifarişlə əvəz edin.",
                "The primary order is not removed — replace it with another order.",
            ),
            {"fields": {"order_id": "əsas sifariş"}},
        )
    if mode == "remove":
        await unlink_order(session, pkg, order.id)
    elif mode == "add" and pkg.order_id is not None:
        await link_order(session, pkg, order, actor_id)
    else:  # replace, or the first order added
        await _set_primary(session, pkg, order, "human", actor_id)
    await bump(session, pkg, REASON)
    action, how = ACTION[mode]
    await record(
        session,
        actor_id=actor_id,
        action=action,
        message=f"{order.po_number} · üsul: {how} · paket v{pkg.version}",
        object_type="order_link",
        object_id=order.id,
        package=pkg,
    )
    await revalidate(session, pkg)
    await session.commit()
