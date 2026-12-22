"""Receivables: package receivable view, payment recording, and entry reversal."""

import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select

from payproof.api.deps import Member, Session, require
from payproof.core.errors import NotFound
from payproof.domain.enums import Currency
from payproof.domain.permissions import Permission
from payproof.domain.receivables import EntryKind
from payproof.repositories.models import receivables as rec_models
from payproof.schemas.packages import Money
from payproof.schemas.receivables import Receivable, ReceivableEntry, RecordPayment, ReverseEntry
from payproof.services import receivables as svc

router = APIRouter(tags=["receivables"])
Viewer = Annotated[Member, Depends(require(Permission.VIEW))]
Manager = Annotated[Member, Depends(require(Permission.MANAGE_RECEIVABLES))]


def _entry_out(e: rec_models.ReceivableEntry) -> ReceivableEntry:
    return ReceivableEntry(
        id=e.id,
        kind=EntryKind(e.kind),
        amount=f"{e.amount:.2f}",
        currency=Currency(e.currency),
        entry_date=e.entry_date,
        reference=e.reference,
        note=e.note,
        reverses_entry_id=e.reverses_entry_id,
        created_at=e.created_at,
    )


@router.get("/packages/{package_id}/receivable")
async def get_receivable(package_id: uuid.UUID, session: Session, member: Viewer) -> Receivable:
    view = await svc.get_view(session, company_id=member.company_id, package_id=package_id)
    if view is None:
        raise NotFound
    rec = view.receivable
    currency = Currency(rec.currency)
    return Receivable(
        id=rec.id,
        package_id=rec.package_id,
        customer_id=rec.customer_id,
        amount=Money(amount=f"{rec.amount:.2f}", currency=currency),
        balance=Money(amount=f"{view.balance:.2f}", currency=currency),
        paid_state=view.paid_state,
        basis_date=rec.basis_date,
        payment_term_days=rec.payment_term_days,
        due_date=rec.due_date,
        overdue_days=view.overdue_days,
        entries=[_entry_out(e) for e in view.entries],
        opened_at=rec.opened_at,
    )


@router.post("/packages/{package_id}/receivable/payments", status_code=201)
async def record_payment(
    package_id: uuid.UUID, body: RecordPayment, session: Session, member: Manager
) -> ReceivableEntry:
    rec_id = await session.scalar(
        select(rec_models.Receivable.id).where(
            rec_models.Receivable.company_id == member.company_id,
            rec_models.Receivable.package_id == package_id,
        )
    )
    if rec_id is None:
        raise NotFound
    entry = await svc.record_payment(
        session,
        actor_id=member.user_id,
        company_id=member.company_id,
        receivable_id=rec_id,
        amount=Decimal(body.amount),
        currency=str(body.currency),
        entry_date=body.entry_date,
        reference=body.reference,
        note=body.note,
    )
    return _entry_out(entry)


@router.post("/receivable-entries/{entry_id}/reverse", status_code=201)
async def reverse_entry(
    entry_id: uuid.UUID, body: ReverseEntry, session: Session, member: Manager
) -> ReceivableEntry:
    entry = await svc.reverse_entry(
        session,
        actor_id=member.user_id,
        company_id=member.company_id,
        entry_id=entry_id,
        reference=body.reference,
        note=body.note,
    )
    return _entry_out(entry)
