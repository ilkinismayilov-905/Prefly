import datetime as dt
import uuid
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from payproof.repositories.orm import Base, TenantEntity


class Receivable(TenantEntity, Base):
    __tablename__ = "receivables"
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["package_id", "company_id"],
            ["invoice_packages.id", "invoice_packages.company_id"],
        ),
        sa.UniqueConstraint("package_id", name="uq_receivables_package_id"),
        sa.UniqueConstraint("id", "company_id", name="uq_receivables_id_company_id"),
        sa.CheckConstraint("amount > 0", name="amount_positive"),
    )

    package_id: Mapped[uuid.UUID] = mapped_column()
    customer_id: Mapped[uuid.UUID] = mapped_column()
    currency: Mapped[str] = mapped_column(sa.CHAR(3))
    amount: Mapped[Decimal] = mapped_column(sa.Numeric(18, 2))
    basis_date: Mapped[dt.date | None] = mapped_column(sa.Date, default=None)
    payment_term_days: Mapped[int | None] = mapped_column(sa.Integer, default=None)
    due_date: Mapped[dt.date | None] = mapped_column(sa.Date, default=None)
    opened_at: Mapped[dt.datetime] = mapped_column(sa.DateTime(True), server_default=sa.func.now())


class ReceivableEntry(TenantEntity, Base):
    __tablename__ = "receivable_entries"
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["receivable_id", "company_id"], ["receivables.id", "receivables.company_id"]
        ),
        sa.ForeignKeyConstraint(
            ["reverses_entry_id", "company_id"],
            ["receivable_entries.id", "receivable_entries.company_id"],
        ),
        sa.UniqueConstraint("id", "company_id", name="uq_receivable_entries_id_company_id"),
        sa.UniqueConstraint(
            "receivable_id",
            "kind",
            "reference",
            name="uq_receivable_entries_receivable_id_kind_reference",
        ),
        sa.Index(
            "uq_receivable_entries_reverses_entry_id",
            "reverses_entry_id",
            unique=True,
            postgresql_where=sa.text("reverses_entry_id IS NOT NULL"),
        ),
        sa.CheckConstraint("kind IN ('PAYMENT', 'REVERSAL')", name="kind_known"),
        sa.CheckConstraint("amount > 0", name="amount_positive"),
        sa.CheckConstraint(
            "length(trim(reference)) > 0 AND length(reference) <= 100", name="reference_length"
        ),
        sa.CheckConstraint("note IS NULL OR length(note) <= 500", name="note_length"),
    )

    receivable_id: Mapped[uuid.UUID] = mapped_column()
    kind: Mapped[str] = mapped_column(sa.Text)
    amount: Mapped[Decimal] = mapped_column(sa.Numeric(18, 2))
    currency: Mapped[str] = mapped_column(sa.CHAR(3))
    entry_date: Mapped[dt.date] = mapped_column(sa.Date)
    reference: Mapped[str] = mapped_column(sa.Text)
    note: Mapped[str | None] = mapped_column(sa.Text, default=None)
    reverses_entry_id: Mapped[uuid.UUID | None] = mapped_column(default=None)
    created_by: Mapped[uuid.UUID] = mapped_column()
    created_at: Mapped[dt.datetime] = mapped_column(sa.DateTime(True), server_default=sa.func.now())


class ReceivableReminder(TenantEntity, Base):
    __tablename__ = "receivable_reminders"
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["receivable_id", "company_id"],
            ["receivables.id", "receivables.company_id"],
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("status IN ('PLANNED', 'CANCELLED', 'SENT')", name="status_known"),
        sa.UniqueConstraint("idempotency_key", name="uq_receivable_reminders_idempotency_key"),
        sa.UniqueConstraint(
            "company_id",
            "receivable_id",
            "reminder_date",
            name="uq_receivable_reminders_company_id_receivable_id_reminder_date",
        ),
    )

    receivable_id: Mapped[uuid.UUID] = mapped_column()
    reminder_date: Mapped[dt.date] = mapped_column(sa.Date)
    idempotency_key: Mapped[str] = mapped_column(sa.Text)
    status: Mapped[str] = mapped_column(sa.Text)
    created_at: Mapped[dt.datetime] = mapped_column(sa.DateTime(True), server_default=sa.func.now())
