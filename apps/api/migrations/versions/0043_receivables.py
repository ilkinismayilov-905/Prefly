"""receivables

Revision ID: 0043
Revises: 0042
Create Date: 2026-12-22 12:27:53.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0043"
down_revision: str | Sequence[str] | None = "0042"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "receivables",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("package_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("basis_date", sa.Date(), nullable=True),
        sa.Column("payment_term_days", sa.Integer(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("opened_at", sa.DateTime(True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("amount > 0", name=op.f("ck_receivables_amount_positive")),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_receivables_company_id_companies")
        ),
        sa.ForeignKeyConstraint(
            ["package_id", "company_id"],
            ["invoice_packages.id", "invoice_packages.company_id"],
            name=op.f("fk_receivables_package_id_invoice_packages"),
        ),
        sa.ForeignKeyConstraint(
            ["customer_id", "company_id"],
            ["customers.id", "customers.company_id"],
            name=op.f("fk_receivables_customer_id_customers"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_receivables")),
        sa.UniqueConstraint("package_id", name=op.f("uq_receivables_package_id")),
        sa.UniqueConstraint("id", "company_id", name=op.f("uq_receivables_id_company_id")),
    )
    op.create_index(op.f("ix_receivables_company_id"), "receivables", ["company_id"], unique=False)
    op.create_table(
        "receivable_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("receivable_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("reference", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("reverses_entry_id", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('PAYMENT', 'REVERSAL')", name=op.f("ck_receivable_entries_kind_known")
        ),
        sa.CheckConstraint("amount > 0", name=op.f("ck_receivable_entries_amount_positive")),
        sa.CheckConstraint(
            "length(trim(reference)) > 0 AND length(reference) <= 100",
            name=op.f("ck_receivable_entries_reference_length"),
        ),
        sa.CheckConstraint(
            "note IS NULL OR length(note) <= 500", name=op.f("ck_receivable_entries_note_length")
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_receivable_entries_company_id_companies"),
        ),
        sa.ForeignKeyConstraint(
            ["receivable_id", "company_id"],
            ["receivables.id", "receivables.company_id"],
            name=op.f("fk_receivable_entries_receivable_id_receivables"),
        ),
        sa.ForeignKeyConstraint(
            ["reverses_entry_id", "company_id"],
            ["receivable_entries.id", "receivable_entries.company_id"],
            name=op.f("fk_receivable_entries_reverses_entry_id_receivable_entries"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_receivable_entries")),
        sa.UniqueConstraint("id", "company_id", name=op.f("uq_receivable_entries_id_company_id")),
        sa.UniqueConstraint(
            "receivable_id",
            "kind",
            "reference",
            name=op.f("uq_receivable_entries_receivable_id_kind_reference"),
        ),
    )
    op.create_index(
        op.f("ix_receivable_entries_company_id"), "receivable_entries", ["company_id"], unique=False
    )
    op.create_index(
        op.f("uq_receivable_entries_reverses_entry_id"),
        "receivable_entries",
        ["reverses_entry_id"],
        unique=True,
        postgresql_where=sa.text("reverses_entry_id IS NOT NULL"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("uq_receivable_entries_reverses_entry_id"), table_name="receivable_entries")
    op.drop_index(op.f("ix_receivable_entries_company_id"), table_name="receivable_entries")
    op.drop_table("receivable_entries")
    op.drop_index(op.f("ix_receivables_company_id"), table_name="receivables")
    op.drop_table("receivables")
