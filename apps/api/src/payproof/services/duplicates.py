"""Duplicate matches of a package (B-35b): candidates are the live packages of the same customer
in the session's company (tenant hook), compared by the pure `domain.duplicates.classify`.

Identity per package: invoice number, invoice date, extracted total + currency, sha256 of the
current invoice version, package version. Seller/buyer VÖEN are not extracted today, so
`_parties` returns (None, None) and SAME_PARTIES (hence a possible similarity) cannot occur yet.
"""

import datetime as dt
import uuid
from collections.abc import Collection
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, ErrorCode, InvalidInput, NotFound
from payproof.core.i18n import Msg
from payproof.domain.duplicates import Identity, Reason, classify
from payproof.repositories import package_reads as reads
from payproof.repositories.models import (
    Document,
    DocumentVersion,
    DuplicateDismissal,
    InvoicePackage,
)
from payproof.services.audit import record
from payproof.services.linking import locked_package
from payproof.services.package_query import PackageState, load_states

HARD = frozenset({Reason.SAME_FILE, Reason.SAME_NUMBER_AND_CUSTOMER})
REASON_MIN, REASON_MAX = 10, 500


class DuplicateInvoice(Conflict):
    code = ErrorCode.DUPLICATE_INVOICE
    message = Msg(
        "Bu faktura bu müştəri üçün artıq mövcuddur.",
        "This invoice already exists for this customer.",
    )


def _parties(_: InvoicePackage) -> tuple[str | None, str | None]:
    """(seller VÖEN, buyer VÖEN) as printed on the invoice — not extracted yet (B-35b)."""
    return None, None


async def _shas(session: AsyncSession, ids: Collection[uuid.UUID]) -> dict[uuid.UUID, str]:
    """sha256 of each package's current (highest) invoice version."""
    rows = await session.execute(
        select(Document.package_id, DocumentVersion.version_no, DocumentVersion.sha256)
        .join(DocumentVersion, DocumentVersion.document_id == Document.id)
        .where(Document.type == "invoice", Document.package_id.in_(list(ids)))
        .order_by(DocumentVersion.version_no)
    )
    return {pid: sha for pid, _, sha in rows.all()}  # the last (highest) version wins


def _identity(st: PackageState, sha: str | None) -> Identity:
    p = st.package
    seller, buyer = _parties(p)
    return Identity(
        customer_id=p.customer_id, seller_voen=seller, buyer_voen=buyer,
        number=p.invoice_number, issued_on=p.invoice_date,
        total=st.total.amount if st.total else None,
        currency=st.total.currency.value if st.total else p.currency,
        sha256=sha, package_id=p.id, version_no=p.version,
    )  # fmt: skip


async def _find(
    session: AsyncSession, new: Identity, *, older_than: InvoicePackage | None = None
) -> list[dict[str, Any]]:
    """DuplicateMatch dicts (openapi) of the other live packages of `new`'s customer.
    `older_than`: skip packages still being created that were created after it (two parallel
    creations of the same file: the first one wins, the later one is the duplicate)."""
    q = select(InvoicePackage.id).where(
        InvoicePackage.customer_id == new.customer_id, InvoicePackage.deleted_at.is_(None)
    )
    if new.package_id is not None:
        q = q.where(InvoicePackage.id != new.package_id)
    ids = list(await session.scalars(q))
    states = {st.package.id: st for st in await load_states(session, ids)} if ids else {}
    if older_than is not None:
        mine = (older_than.created_at, older_than.id)
        states = {
            k: st
            for k, st in states.items()
            if not (st.package.processing and (st.package.created_at, k) > mine)
        }
    shas = await _shas(session, states)
    verdict = classify(new, [_identity(st, shas.get(k)) for k, st in states.items()])
    out = []
    for m in verdict.matches:
        if m.package_id is None or Reason.SAME_PACKAGE_NEW_VERSION in m.reasons:
            continue
        st = states[m.package_id]
        out.append(
            {
                "package_id": str(m.package_id),
                "invoice_number": st.package.invoice_number,
                "status": st.status.value,
                "version_no": st.package.version,
                "hard": bool(HARD & set(m.reasons)),
                "reasons": [r.value for r in m.reasons],
            }
        )
    return out


async def identity_of(session: AsyncSession, pkg: InvoicePackage) -> Identity:
    [st] = await load_states(session, [pkg.id])
    return _identity(st, (await _shas(session, [pkg.id])).get(pkg.id))


async def matches_for(session: AsyncSession, package_id: uuid.UUID) -> list[dict[str, Any]]:
    """Matches of a live package of the session's company; anything else is NotFound."""
    pkg = await session.scalar(
        select(InvoicePackage).where(
            InvoicePackage.id == package_id, InvoicePackage.deleted_at.is_(None)
        )
    )
    if pkg is None:
        raise NotFound
    return await _find(session, await identity_of(session, pkg))


async def matches_for_new(session: AsyncSession, new: Identity) -> list[dict[str, Any]]:
    """A package not written yet (create): every live package of the customer is a candidate."""
    return await _find(session, new)


async def hard_conflicts(session: AsyncSession, pkg: InvoicePackage) -> list[dict[str, Any]]:
    """For the creating job: all matches when any is hard, else []. Later parallel creations
    are not counted against this one (see `_find`)."""
    found = await _find(session, await identity_of(session, pkg), older_than=pkg)
    return found if any(m["hard"] for m in found) else []


async def _dismissal(session: AsyncSession, package_id: uuid.UUID) -> dict[str, Any] | None:
    row = await session.scalar(
        select(DuplicateDismissal).where(DuplicateDismissal.package_id == package_id)
    )
    if row is None:
        return None
    user, role = (await reads.owners(session, {row.dismissed_by}))[row.dismissed_by]
    by = {"id": user.id, "full_name": user.full_name, "title": user.title, "role": role}
    return {"reason": row.reason, "by": by, "at": row.dismissed_at}


async def review(session: AsyncSession, package_id: uuid.UUID) -> dict[str, Any]:
    """DuplicateReview (openapi)."""
    matches = await matches_for(session, package_id)
    return {"matches": matches, "dismissal": await _dismissal(session, package_id)}


async def dismiss(
    session: AsyncSession, *, actor_id: uuid.UUID, package_id: uuid.UUID, reason: str
) -> dict[str, Any]:
    """Record why the soft matches are legitimate. Hard match -> 409; same reason again -> no
    change and no audit event; a different reason replaces the row and is audited."""
    reason = reason.strip()
    if not REASON_MIN <= len(reason) <= REASON_MAX:
        raise InvalidInput(details={"fields": {"reason": "length"}})
    pkg = await locked_package(session, package_id)  # dismissals of one package run in turn
    matches = await matches_for(session, pkg.id)
    if any(m["hard"] for m in matches):
        raise DuplicateInvoice(
            Msg(
                "Eyni fayl və ya eyni faktura nömrəsi rədd edilə bilməz.",
                "The same file or the same invoice number cannot be dismissed.",
            ),
            {"matches": matches},
        )
    row = await session.scalar(
        select(DuplicateDismissal).where(DuplicateDismissal.package_id == pkg.id)
    )
    if row is None or row.reason != reason:
        now = dt.datetime.now(dt.UTC)
        if row is None:
            row = DuplicateDismissal(
                company_id=pkg.company_id, package_id=pkg.id, reason=reason,
                dismissed_by=actor_id, dismissed_at=now,
            )  # fmt: skip
            session.add(row)
        else:
            row.reason, row.dismissed_by, row.dismissed_at = reason, actor_id, now
        await session.flush()
        await record(
            session, actor_id=actor_id, action="package.duplicate_dismissed",
            message=f"Oxşarlıq qəbul edilmədi: {reason}", package=pkg,
            detail={"reason": reason, "matches": [m["package_id"] for m in matches]},
        )  # fmt: skip
    await session.commit()
    return await review(session, pkg.id)
