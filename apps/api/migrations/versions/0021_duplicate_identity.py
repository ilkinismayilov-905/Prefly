"""duplicate identity

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-18 11:43:57.495837

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0021"
down_revision: str | Sequence[str] | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _backfill() -> None:
    """Fill the comparison key of existing packages with the domain normaliser.

    Legacy rows that would collide on the key (the same number written two ways) keep NULL for
    the later ones, so the new unique index never blocks the migration; the earlier row wins.
    """
    from payproof.domain.duplicate_norm import normalize_number

    conn = op.get_bind()
    rows = conn.execute(
        sa.text(
            "SELECT id, company_id, customer_id, invoice_number FROM invoice_packages "
            "WHERE invoice_number IS NOT NULL AND deleted_at IS NULL ORDER BY created_at, id"
        )
    ).all()
    seen: set[tuple[object, object, str]] = set()
    for row in rows:
        norm = normalize_number(row.invoice_number)
        if norm is None or (row.company_id, row.customer_id, norm) in seen:
            continue
        seen.add((row.company_id, row.customer_id, norm))
        conn.execute(
            sa.text("UPDATE invoice_packages SET invoice_number_norm = :n WHERE id = :i"),
            {"n": norm, "i": row.id},
        )


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "duplicate_dismissals",
        sa.Column("package_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("dismissed_by", sa.Uuid(), nullable=False),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "length(reason) BETWEEN 10 AND 500", name=op.f("ck_duplicate_dismissals_reason_length")
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_duplicate_dismissals_company_id_companies"),
        ),
        sa.ForeignKeyConstraint(
            ["dismissed_by", "company_id"],
            ["memberships.user_id", "memberships.company_id"],
            name=op.f("fk_duplicate_dismissals_dismissed_by_memberships"),
        ),
        sa.ForeignKeyConstraint(
            ["package_id", "company_id"],
            ["invoice_packages.id", "invoice_packages.company_id"],
            name=op.f("fk_duplicate_dismissals_package_id_invoice_packages"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_duplicate_dismissals")),
        sa.UniqueConstraint("id", "company_id", name=op.f("uq_duplicate_dismissals_id_company_id")),
        sa.UniqueConstraint("package_id", name=op.f("uq_duplicate_dismissals_package_id")),
    )
    op.create_index(
        op.f("ix_duplicate_dismissals_company_id"),
        "duplicate_dismissals",
        ["company_id"],
        unique=False,
    )
    op.add_column("invoice_packages", sa.Column("invoice_number_norm", sa.Text(), nullable=True))
    _backfill()
    op.create_index(
        "uq_invoice_packages_live_invoice_number_norm",
        "invoice_packages",
        ["company_id", "customer_id", "invoice_number_norm"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "uq_invoice_packages_live_invoice_number_norm",
        table_name="invoice_packages",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_column("invoice_packages", "invoice_number_norm")
    op.drop_index(op.f("ix_duplicate_dismissals_company_id"), table_name="duplicate_dismissals")
    op.drop_table("duplicate_dismissals")
