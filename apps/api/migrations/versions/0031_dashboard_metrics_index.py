"""dashboard metrics: tenant-first index on live tasks per package (B-41)

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-19 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0031"
down_revision: str | Sequence[str] | None = "0030"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # EXPLAIN on 5 tenants x 5000 packages: a 20-package filter scanned all 10k tasks of the
    # tenant via ix_resolution_tasks_company_id (1.35 ms); with this index 40 rows (0.11 ms)
    op.create_index(
        "ix_resolution_tasks_company_id_package_id",
        "resolution_tasks",
        ["company_id", "package_id"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "ix_resolution_tasks_company_id_package_id",
        table_name="resolution_tasks",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
