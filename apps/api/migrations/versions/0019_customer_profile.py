"""customer profile fields and archive

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-17 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0019"
down_revision: str | Sequence[str] | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema (additive, nullable: existing customers stay valid)."""
    op.add_column("customers", sa.Column("contact_name", sa.Text(), nullable=True))
    op.add_column("customers", sa.Column("contact_phone", sa.Text(), nullable=True))
    op.add_column("customers", sa.Column("finance_email", sa.Text(), nullable=True))
    op.add_column("customers", sa.Column("payment_term_days", sa.Integer(), nullable=True))
    op.add_column("customers", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        op.f("ck_customers_payment_term_range"),
        "customers",
        "payment_term_days IS NULL OR payment_term_days BETWEEN 0 AND 365",
    )
    # VÖEN is not unique (duplicates are warned about, not forbidden): index for the lookup
    op.create_index("ix_customers_company_voen", "customers", ["company_id", "voen"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_customers_company_voen", table_name="customers")
    op.drop_constraint(op.f("ck_customers_payment_term_range"), "customers", type_="check")
    for col in (
        "archived_at",
        "payment_term_days",
        "finance_email",
        "contact_phone",
        "contact_name",
    ):
        op.drop_column("customers", col)
