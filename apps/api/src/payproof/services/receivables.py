"""Receivable ledger service: export opening, payments, reversals, and views."""

import datetime as dt
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput, NotFound
from payproof.core.i18n import Msg
from payproof.domain import receivables as domain
from payproof.repositories.models.receivables import Receivable, ReceivableEntry
from payproof.services.audit import record
from payproof.services.receivable_reminders import enqueue_reminder_job

# Shortcut: per-company timezone is not stored yet.
_COMPANY_TIMEZONE = "Asia/Baku"
_UQ_REF = "uq_receivable_entries_receivable_id_kind_reference"
_UQ_REV = "uq_receivable_entries_reverses_entry_id"
_DUP_MSG = Msg("Bu istinadla qeyd artıq var.", "An entry with this reference already exists.")
_REV_MSG = Msg("Bu ödəniş artıq geri qaytarılıb.", "This payment is already reversed.")
_RULE_MSG = {
    "NON_POSITIVE": Msg("Məbləğ müsbət olmalıdır.", "Amount must be positive."),
    "SCALE": Msg("Məbləğdə ən çox 2 onluq rəqəm ola bilər.", "Amount may have at most 2 decimals."),
    "CURRENCY": Msg(
        "Valyuta qeydin valyutası ilə eyni deyil.", "Currency does not match the receivable."
    ),
    "OVERPAYMENT": Msg("Məbləğ qalıqdan böyükdür.", "Amount exceeds the remaining balance."),
    "NOT_PAYMENT": Msg(
        "Yalnız ödəniş qeydi geri qaytarıla bilər.", "Only payment entries can be reversed."
    ),
}


@dataclass(frozen=True)
class ReceivableView:
    receivable: Receivable
    entries: list[ReceivableEntry]
    balance: Decimal
    paid_state: domain.PaidState
    overdue_days: int | None


def _map_rule_error(exc: domain.ReceivableRuleError) -> Conflict | InvalidInput:
    if exc.code == "ALREADY_REVERSED":
        return Conflict(_REV_MSG, {"reason": exc.code})
    return InvalidInput(_RULE_MSG.get(exc.code, str(exc)), {"reason": exc.code})


def _clean_ref_note(reference: str, note: str | None) -> tuple[str, str | None]:
    ref, cleaned = reference.strip(), (note.strip() if note is not None else "")
    if not ref or len(ref) > 100:
        raise InvalidInput(
            Msg("İstinad 1–100 simvol olmalıdır.", "Reference must be 1–100 characters."),
            {"fields": {"reference": "invalid"}},
        )
    if len(cleaned) > 500:
        raise InvalidInput(
            Msg("Qeyd 500 simvoldan uzun ola bilməz.", "Note max 500 characters."),
            {"fields": {"note": "too_long"}},
        )
    return ref, cleaned or None


async def _load_entries(
    session: AsyncSession, company_id: uuid.UUID, receivable_id: uuid.UUID
) -> list[ReceivableEntry]:
    stmt = select(ReceivableEntry).where(
        ReceivableEntry.company_id == company_id, ReceivableEntry.receivable_id == receivable_id
    )
    stmt = stmt.order_by(ReceivableEntry.created_at.asc(), ReceivableEntry.id.asc())
    return list((await session.scalars(stmt)).all())


async def _lock_and_load(
    session: AsyncSession, company_id: uuid.UUID, receivable_id: uuid.UUID
) -> tuple[Receivable, list[ReceivableEntry]]:
    stmt = select(Receivable).where(
        Receivable.id == receivable_id, Receivable.company_id == company_id
    )
    if (rec := await session.scalar(stmt.with_for_update())) is None:
        raise NotFound
    return rec, await _load_entries(session, company_id, rec.id)


async def _commit_entry(
    session: AsyncSession,
    rec: Receivable,
    entries: list[ReceivableEntry],
    entry: ReceivableEntry,
    ref: str,
) -> ReceivableEntry:
    session.add(entry)
    try:
        await session.flush()
        bal = domain.balance(
            rec.amount, (domain.Entry(e.kind, e.amount, e.id) for e in (*entries, entry))
        )
        await enqueue_reminder_job(
            session,
            company_id=rec.company_id,
            receivable_id=rec.id,
            due_date=rec.due_date,
            balance=bal,
            company_timezone=_COMPANY_TIMEZONE,
            today=entry.entry_date,
        )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        orig = exc.orig
        names = {
            getattr(o, "constraint_name", None)
            or getattr(getattr(o, "diag", None), "constraint_name", None)
            for o in ((orig, getattr(orig, "__cause__", None)) if orig is not None else ())
        }
        raw = str(orig or "")
        if _UQ_REV in names or _UQ_REV in raw:
            raise Conflict(_REV_MSG, {"reason": "ALREADY_REVERSED"}) from exc
        if _UQ_REF in names or _UQ_REF in raw:
            raise Conflict(_DUP_MSG, {"reason": "DUPLICATE_REFERENCE", "reference": ref}) from exc
        raise
    return entry


async def open_for_export(
    session: AsyncSession,
    *,
    company_id: uuid.UUID,
    package_id: uuid.UUID,
    customer_id: uuid.UUID,
    currency: str,
    amount: Decimal,
    basis_date: dt.date | None = None,
    payment_term_days: int | None = None,
) -> Receivable:
    """Create a receivable for an exported package, idempotently per package."""
    if not isinstance(amount, Decimal):
        raise TypeError("Money amount must be Decimal, never float")
    if not amount.is_finite() or amount <= domain.ZERO:
        raise InvalidInput("Amount must be positive", {"reason": "NON_POSITIVE"})
    exp = amount.as_tuple().exponent
    if not isinstance(exp, int) or exp < -2:
        raise InvalidInput("Amount must have at most 2 decimal places", {"reason": "SCALE"})
    stmt = select(Receivable).where(
        Receivable.company_id == company_id, Receivable.package_id == package_id
    )
    if (existing := await session.scalar(stmt)) is not None:
        return existing
    due = domain.due_date(basis_date, payment_term_days)
    rec = Receivable(
        company_id=company_id,
        package_id=package_id,
        customer_id=customer_id,
        currency=currency,
        amount=amount.quantize(domain.CENT),
        basis_date=basis_date,
        payment_term_days=payment_term_days,
        due_date=due,
    )
    try:
        async with session.begin_nested():
            session.add(rec)
            await session.flush()
    except IntegrityError:
        if (existing := await session.scalar(stmt)) is not None:
            return existing
        raise
    await enqueue_reminder_job(
        session,
        company_id=rec.company_id,
        receivable_id=rec.id,
        due_date=rec.due_date,
        balance=rec.amount,
        company_timezone=_COMPANY_TIMEZONE,
        today=basis_date if basis_date is not None else dt.datetime.now(dt.UTC).date(),
    )
    return rec


async def record_payment(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    company_id: uuid.UUID,
    receivable_id: uuid.UUID,
    amount: Decimal,
    currency: str,
    entry_date: dt.date,
    reference: str,
    note: str | None = None,
) -> ReceivableEntry:
    """Record a payment entry against a receivable under FOR UPDATE lock."""
    if not isinstance(amount, Decimal):
        raise TypeError("Money amount must be Decimal, never float")
    ref, clean_note = _clean_ref_note(reference, note)
    rec, entries = await _lock_and_load(session, company_id, receivable_id)
    if any(e.kind == domain.EntryKind.PAYMENT and e.reference == ref for e in entries):
        raise Conflict(_DUP_MSG, {"reason": "DUPLICATE_REFERENCE", "reference": ref})
    bal = domain.balance(rec.amount, (domain.Entry(e.kind, e.amount, e.id) for e in entries))
    try:
        domain.check_payment(amount, currency, rec.currency, bal)
    except domain.ReceivableRuleError as exc:
        raise _map_rule_error(exc) from exc
    entry = ReceivableEntry(
        company_id=company_id,
        receivable_id=rec.id,
        kind=domain.EntryKind.PAYMENT.value,
        amount=amount.quantize(domain.CENT),
        currency=currency,
        entry_date=entry_date,
        reference=ref,
        note=clean_note,
        reverses_entry_id=None,
        created_by=actor_id,
    )
    await record(
        session, actor_id=actor_id, action="receivable.payment_recorded",
        message="Receivable payment recorded", object_type="receivable", object_id=rec.id,
        detail={"reference": ref, "amount": str(entry.amount), "currency": currency},
        company_id=company_id,
    )  # fmt: skip
    return await _commit_entry(session, rec, entries, entry, ref)


async def reverse_entry(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    company_id: uuid.UUID,
    entry_id: uuid.UUID,
    reference: str,
    note: str | None = None,
) -> ReceivableEntry:
    """Append a REVERSAL entry for an existing payment under FOR UPDATE lock."""
    ref, clean_note = _clean_ref_note(reference, note)
    orig_stmt = select(ReceivableEntry).where(
        ReceivableEntry.id == entry_id, ReceivableEntry.company_id == company_id
    )
    if (orig := await session.scalar(orig_stmt)) is None:
        raise NotFound
    rec, entries = await _lock_and_load(session, company_id, orig.receivable_id)
    already_reversed = any(e.reverses_entry_id == orig.id for e in entries)
    try:
        domain.check_reversal(domain.Entry(orig.kind, orig.amount, orig.id), already_reversed)
    except domain.ReceivableRuleError as exc:
        raise _map_rule_error(exc) from exc
    if any(e.kind == domain.EntryKind.REVERSAL and e.reference == ref for e in entries):
        raise Conflict(_DUP_MSG, {"reason": "DUPLICATE_REFERENCE", "reference": ref})
    rev = ReceivableEntry(
        company_id=company_id,
        receivable_id=rec.id,
        kind=domain.EntryKind.REVERSAL.value,
        amount=orig.amount.quantize(domain.CENT),
        currency=orig.currency,
        entry_date=dt.datetime.now(dt.UTC).date(),
        reference=ref,
        note=clean_note,
        reverses_entry_id=orig.id,
        created_by=actor_id,
    )
    await record(
        session, actor_id=actor_id, action="receivable.reversed",
        message="Receivable payment reversed", object_type="receivable", object_id=rec.id,
        detail={"reference": ref, "reverses_entry_id": str(orig.id), "amount": str(rev.amount)},
        company_id=company_id,
    )  # fmt: skip
    return await _commit_entry(session, rec, entries, rev, ref)


async def get_view(
    session: AsyncSession,
    *,
    company_id: uuid.UUID,
    package_id: uuid.UUID,
    today: dt.date | None = None,
) -> ReceivableView | None:
    """Return a package's receivable, entries, balance, paid state, and overdue days."""
    stmt = select(Receivable).where(
        Receivable.company_id == company_id, Receivable.package_id == package_id
    )
    if (rec := await session.scalar(stmt)) is None:
        return None
    entries = await _load_entries(session, company_id, rec.id)
    bal = domain.balance(rec.amount, (domain.Entry(e.kind, e.amount, e.id) for e in entries))
    as_of = today if today is not None else dt.datetime.now(dt.UTC).date()
    return ReceivableView(
        receivable=rec,
        entries=entries,
        balance=bal,
        paid_state=domain.paid_state(rec.amount, bal),
        overdue_days=domain.overdue_days(rec.due_date, bal, as_of),
    )
