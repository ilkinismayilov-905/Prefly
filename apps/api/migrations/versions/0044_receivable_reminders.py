"""receivable_reminders

Revision ID: 0044
Revises: 0043
Create Date: 2026-12-22 23:52:34.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0044"
down_revision: str | Sequence[str] | None = "0043"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "receivable_reminders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("receivable_id", sa.Uuid(), nullable=False),
        sa.Column("reminder_date", sa.Date(), nullable=False),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('PLANNED', 'CANCELLED', 'SENT')",
            name=op.f("ck_receivable_reminders_status_known"),
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_receivable_reminders_company_id_companies"),
        ),
        sa.ForeignKeyConstraint(
            ["receivable_id", "company_id"],
            ["receivables.id", "receivables.company_id"],
            ondelete="CASCADE",
            name=op.f("fk_receivable_reminders_receivable_id_receivables"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_receivable_reminders")),
        sa.UniqueConstraint(
            "idempotency_key", name=op.f("uq_receivable_reminders_idempotency_key")
        ),
        sa.UniqueConstraint(
            "company_id",
            "receivable_id",
            "reminder_date",
            name=op.f("uq_receivable_reminders_company_id_receivable_id_reminder_date"),
        ),
    )
    op.create_index(
        op.f("ix_receivable_reminders_company_id"),
        "receivable_reminders",
        ["company_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_receivable_reminders_company_id"), table_name="receivable_reminders")
    op.drop_table("receivable_reminders")
