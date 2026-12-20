"""inbox aliases: per-company inbound email aliases (B-43a)

Revision ID: 0033
Revises: 0032
Create Date: 2026-12-20 05:05:40.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0033"
down_revision: str | Sequence[str] | None = "0032"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "inbox_aliases",
        sa.Column("alias", sa.String(length=12), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
            "alias ~ '^[abcdefghjkmnpqrstuvwxyz23456789]{12}$'",
            name=op.f("ck_inbox_aliases_alias_format"),
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_inbox_aliases_company_id_companies")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inbox_aliases")),
        sa.UniqueConstraint("alias", name=op.f("uq_inbox_aliases_alias")),
        sa.UniqueConstraint("id", "company_id", name=op.f("uq_inbox_aliases_id_company_id")),
    )
    op.create_index(
        op.f("ix_inbox_aliases_company_id"), "inbox_aliases", ["company_id"], unique=False
    )
    op.create_index(
        "uq_inbox_aliases_company_active",
        "inbox_aliases",
        ["company_id"],
        unique=True,
        postgresql_where=sa.text("active"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "uq_inbox_aliases_company_active",
        table_name="inbox_aliases",
        postgresql_where=sa.text("active"),
    )
    op.drop_index(op.f("ix_inbox_aliases_company_id"), table_name="inbox_aliases")
    op.drop_table("inbox_aliases")
