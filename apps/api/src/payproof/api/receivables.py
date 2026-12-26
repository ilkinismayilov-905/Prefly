"""Receivables: package receivable view, payment recording, and entry reversal."""

import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select

from payproof.api.deps import Member, Session, require
from payproof.core.errors import InvalidInput, NotFound
from payproof.core.paging import decode_cursor, encode_cursor
from payproof.domain.enums import Currency
from payproof.domain.permissions import Permission
from payproof.domain.receivables import EntryKind
from payproof.repositories.models import receivables as rec_models
from payproof.schemas.packages import CustomerRef, Money, PackageRef
from payproof.schemas.receivables import (
    Receivable,
    ReceivableEntry,
    ReceivableReport,
    ReceivableRow,
    ReceivableTotal,
    RecordPayment,
    ReminderPreview,
    ReverseEntry,
)
from payproof.services import receivable_report as report
from payproof.services import receivables as svc
from payproof.services import reminder_preview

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


_CSV_ALL = 1_000_000


@router.get("/receivables", response_model=ReceivableReport)
async def list_receivables(
    session: Session,
    member: Viewer,
    customer_id: uuid.UUID | None = None,
    currency: Currency | None = None,
    date_from: Annotated[dt.date | None, Query(alias="from")] = None,
    date_to: Annotated[dt.date | None, Query(alias="to")] = None,
    format: Literal["json", "csv"] = "json",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: str | None = None,
) -> ReceivableReport | Response:
    if date_from and date_to and date_to < date_from:
        raise InvalidInput(details={"fields": {"to": "`from` tarixindən əvvəl ola bilməz"}})
    csv = format == "csv"
    offset = 0 if csv else decode_cursor(cursor)
    result = await report.build(
        session,
        company_id=member.company_id,
        today=dt.datetime.now(dt.UTC).date(),
        limit=_CSV_ALL if csv else limit,
        offset=offset,
        customer_id=customer_id,
        currency=currency.value if currency else None,
        due_from=date_from,
        due_to=date_to,
    )
    if csv:
        return Response(
            report.to_csv(result.rows),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="receivables.csv"'},
        )
    return ReceivableReport(
        items=[
            ReceivableRow(
                id=r.id,
                package=PackageRef(id=r.package_id, invoice_number=r.invoice_number),
                customer=CustomerRef(id=r.customer_id, name=r.customer_name),
                amount=Money(amount=f"{r.amount:.2f}", currency=Currency(r.currency)),
                balance=Money(amount=f"{r.balance:.2f}", currency=Currency(r.currency)),
                paid_state=r.paid_state,
                due_date=r.due_date,
                overdue_days=r.overdue_days,
                aging_bucket=r.aging_bucket,
            )
            for r in result.rows
        ],
        totals=[
            ReceivableTotal(
                currency=Currency(t.currency),
                count=t.count,
                amount=Money(amount=f"{t.amount:.2f}", currency=Currency(t.currency)),
                balance=Money(amount=f"{t.balance:.2f}", currency=Currency(t.currency)),
                overdue_balance=Money(
                    amount=f"{t.overdue_balance:.2f}", currency=Currency(t.currency)
                ),
            )
            for t in result.totals
        ],
        total_count=result.total_count,
        excluded_unknown_due=result.excluded_unknown_due,
        next_cursor=(
            encode_cursor(offset + limit) if offset + limit < result.total_count else None
        ),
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


@router.get("/packages/{package_id}/receivable/reminder-preview")
async def get_reminder_preview(
    package_id: uuid.UUID, session: Session, member: Manager
) -> ReminderPreview:
    draft = await reminder_preview.build(
        session,
        company_id=member.company_id,
        package_id=package_id,
        today=dt.datetime.now(dt.UTC).date(),
    )
    return ReminderPreview(status="DRAFT", subject=draft.subject, body=draft.body)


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
