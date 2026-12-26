"""Overdue reminder preview (W-45): builds the draft text only, nothing is sent or stored."""

import datetime as dt
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, NotFound
from payproof.core.i18n import Msg
from payproof.domain import receivables as domain
from payproof.domain.reminder_drafts import ReminderDraft, build_reminder_draft
from payproof.repositories.models import Customer
from payproof.services import receivables as svc

_MSG = {
    "PAID": Msg("Qalıq yoxdur — xatırlatma lazım deyil.", "Nothing is owed — no reminder needed."),
    "DUE_DATE_UNKNOWN": Msg(
        "Son ödəmə tarixi naməlumdur — xatırlatma hazırlanmır.",
        "The due date is unknown — no reminder is prepared.",
    ),
    "NOT_OVERDUE": Msg("Son ödəmə tarixi hələ çatmayıb.", "The due date has not passed yet."),
}


async def build(
    session: AsyncSession, *, company_id: uuid.UUID, package_id: uuid.UUID, today: dt.date
) -> ReminderDraft:
    view = await svc.get_view(session, company_id=company_id, package_id=package_id, today=today)
    if view is None:
        raise NotFound
    rec = view.receivable
    reason = (
        "PAID"
        if view.balance <= domain.ZERO
        else "DUE_DATE_UNKNOWN"
        if rec.due_date is None
        else "NOT_OVERDUE"
        if rec.due_date >= today
        else None
    )
    if reason is not None or rec.due_date is None:
        key = reason or "DUE_DATE_UNKNOWN"
        raise Conflict(_MSG[key], {"reason": key})
    name = await session.scalar(
        select(Customer.name).where(
            Customer.id == rec.customer_id, Customer.company_id == company_id
        )
    )
    return build_reminder_draft(rec.id, name or "", rec.currency, view.balance, rec.due_date, today)
