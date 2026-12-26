"""Receivable report (W-45): filtered rows, per-currency totals and CSV — read-only."""

import datetime as dt
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import Subquery, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain import receivables as domain
from payproof.domain.format import csv_cell
from payproof.repositories.models import Customer, InvoicePackage
from payproof.repositories.models.receivables import Receivable, ReceivableEntry

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class Row:
    id: uuid.UUID
    package_id: uuid.UUID
    invoice_number: str
    customer_id: uuid.UUID
    customer_name: str
    currency: str
    amount: Decimal
    balance: Decimal
    paid_state: domain.PaidState
    due_date: dt.date | None
    overdue_days: int | None
    aging_bucket: str


@dataclass(frozen=True)
class Total:
    currency: str
    count: int
    amount: Decimal
    balance: Decimal
    overdue_balance: Decimal


@dataclass(frozen=True)
class Report:
    rows: list[Row]
    totals: list[Total]
    total_count: int
    excluded_unknown_due: int


def _ledger() -> Subquery:
    """Per-receivable ledger delta in SQL: reversals add back, payments subtract."""
    delta = func.coalesce(
        func.sum(
            case(
                (ReceivableEntry.kind == domain.EntryKind.PAYMENT.value, -ReceivableEntry.amount),
                else_=ReceivableEntry.amount,
            )
        ),
        0,
    )
    return (
        select(ReceivableEntry.receivable_id.label("rid"), delta.label("delta"))
        .group_by(ReceivableEntry.receivable_id)
        .subquery()
    )


async def build(
    session: AsyncSession,
    *,
    company_id: uuid.UUID,
    today: dt.date,
    limit: int,
    offset: int,
    customer_id: uuid.UUID | None = None,
    currency: str | None = None,
    due_from: dt.date | None = None,
    due_to: dt.date | None = None,
) -> Report:
    ledger = _ledger()
    balance = (Receivable.amount + func.coalesce(ledger.c.delta, 0)).label("balance")
    base = (
        select(Receivable, InvoicePackage.invoice_number, Customer.name, balance)
        .join(InvoicePackage, InvoicePackage.id == Receivable.package_id)
        .join(Customer, Customer.id == Receivable.customer_id)
        .outerjoin(ledger, ledger.c.rid == Receivable.id)
        .where(Receivable.company_id == company_id)
    )
    if customer_id is not None:
        base = base.where(Receivable.customer_id == customer_id)
    if currency is not None:
        base = base.where(Receivable.currency == currency)
    ranged = due_from is not None or due_to is not None
    excluded = 0
    if ranged:
        unknown = base.where(Receivable.due_date.is_(None)).subquery()
        excluded = int(await session.scalar(select(func.count()).select_from(unknown)) or 0)
        base = base.where(Receivable.due_date.is_not(None))
        if due_from is not None:
            base = base.where(Receivable.due_date >= due_from)
        if due_to is not None:
            base = base.where(Receivable.due_date <= due_to)

    page = base.order_by(Receivable.due_date.asc().nulls_last(), Receivable.id.asc())
    result = await session.execute(page.limit(limit).offset(offset))
    rows = []
    for rec, number, name, bal in result.all():
        bal = Decimal(bal).quantize(domain.CENT)
        overdue = domain.overdue_days(rec.due_date, bal, today)
        rows.append(
            Row(
                id=rec.id, package_id=rec.package_id, invoice_number=number or "",
                customer_id=rec.customer_id, customer_name=name, currency=rec.currency,
                amount=rec.amount, balance=bal, paid_state=domain.paid_state(rec.amount, bal),
                due_date=rec.due_date, overdue_days=overdue,
                aging_bucket=domain.aging_bucket(overdue, rec.due_date is not None),
            )
        )  # fmt: skip

    sub = base.subquery()
    late = case(
        (
            (sub.c.due_date < today) & (sub.c.balance > 0),
            sub.c.balance,
        ),
        else_=0,
    )
    agg = await session.execute(
        select(
            sub.c.currency,
            func.count(),
            func.sum(sub.c.amount),
            func.sum(sub.c.balance),
            func.sum(late),
        )
        .group_by(sub.c.currency)
        .order_by(sub.c.currency)
    )
    q = Decimal("0.01")
    totals = [
        Total(c, n, Decimal(a).quantize(q), Decimal(b).quantize(q), Decimal(o).quantize(q))
        for c, n, a, b, o in agg.all()
    ]
    return Report(rows, totals, sum(t.count for t in totals), excluded)


CSV_HEADER = (
    "invoice_number", "customer", "currency", "amount", "balance",
    "paid_state", "due_date", "overdue_days", "aging_bucket",
)  # fmt: skip


def to_csv(rows: list[Row]) -> str:
    """Every filtered row. UTF-8 BOM + CRLF, cells quoted and never a formula (as the audit CSV)."""
    lines = [",".join(CSV_HEADER)]
    for r in rows:
        cells = (
            r.invoice_number, r.customer_name, r.currency, f"{r.amount:.2f}", f"{r.balance:.2f}",
            r.paid_state.value, r.due_date.isoformat() if r.due_date else None, r.overdue_days,
            r.aging_bucket,
        )  # fmt: skip
        lines.append(",".join(csv_cell(c) for c in cells))
    return "\ufeff" + "\r\n".join(lines) + "\r\n"
