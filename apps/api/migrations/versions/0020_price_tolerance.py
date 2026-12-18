"""requirement sets: unit-price tolerance

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-18 09:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0020"
down_revision: str | Sequence[str] | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema (additive; NULL = exact price match, as before)."""
    op.add_column("requirement_sets", sa.Column("price_tolerance", sa.Numeric(3, 2), nullable=True))
    op.create_check_constraint(
        op.f("ck_requirement_sets_price_tolerance_range"),
        "requirement_sets",
        "price_tolerance IS NULL OR price_tolerance BETWEEN 0 AND 1",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        op.f("ck_requirement_sets_price_tolerance_range"), "requirement_sets", type_="check"
    )
    op.drop_column("requirement_sets", "price_tolerance")
