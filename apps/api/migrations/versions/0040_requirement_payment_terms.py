"""requirement sets payment term days

Revision ID: 0040
Revises: 0039
Create Date: 2026-12-20 20:09:24.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0040"
down_revision: str | Sequence[str] | None = "0039"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "requirement_sets",
        sa.Column("payment_term_days", sa.Integer(), nullable=True),
    )
    op.create_check_constraint(
        op.f("ck_requirement_sets_payment_term_range"),
        "requirement_sets",
        "payment_term_days IS NULL OR payment_term_days BETWEEN 0 AND 365",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        op.f("ck_requirement_sets_payment_term_range"),
        "requirement_sets",
        type_="check",
    )
    op.drop_column("requirement_sets", "payment_term_days")
