"""contract review items table

Revision ID: 0041
Revises: 0040
Create Date: 2026-12-21 00:38:40.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0041"
down_revision: str | Sequence[str] | None = "0040"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_unique_constraint(
        "uq_customer_contracts_id_company",
        "customer_contracts",
        ["id", "company_id"],
    )
    op.create_table(
        "contract_review_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("contract_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="OPEN", nullable=False),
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
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.ForeignKeyConstraint(
            ["customer_id", "company_id"],
            ["customers.id", "customers.company_id"],
        ),
        sa.ForeignKeyConstraint(
            ["contract_id", "company_id"],
            ["customer_contracts.id", "customer_contracts.company_id"],
        ),
        sa.CheckConstraint(
            "reason IN ('CONFLICT', 'EXPIRED')",
            name=op.f("ck_contract_review_items_reason_known"),
        ),
        sa.CheckConstraint(
            "length(value) > 0",
            name=op.f("ck_contract_review_items_value_nonempty"),
        ),
        sa.CheckConstraint(
            "status IN ('OPEN', 'DISMISSED')",
            name=op.f("ck_contract_review_items_status_known"),
        ),
    )
    op.create_index(
        op.f("ix_contract_review_items_company_id"),
        "contract_review_items",
        ["company_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f("ix_contract_review_items_company_id"),
        table_name="contract_review_items",
    )
    op.drop_table("contract_review_items")
    op.drop_constraint("uq_customer_contracts_id_company", "customer_contracts", type_="unique")
