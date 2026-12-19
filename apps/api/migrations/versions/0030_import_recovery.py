"""import recovery: item claim time (lease) and the batch purge job (B-40b)

Revision ID: 0030
Revises: 0029
Create Date: 2026-12-19 11:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0030"
down_revision: str | Sequence[str] | None = "0029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = "'extract_document', 'create_package', 'purge_upload_sessions', 'process_import_batch'"


def upgrade() -> None:
    """Upgrade schema."""
    # when the current PROCESSING claim was taken; NULL on rows claimed before this revision,
    # which the next run treats as expired
    op.add_column(
        "import_batch_items",
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_constraint(op.f("ck_jobs_kind_known"), "jobs", type_="check")
    op.create_check_constraint(
        op.f("ck_jobs_kind_known"), "jobs", f"kind IN ({KINDS}, 'purge_import_batches')"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM jobs WHERE kind = 'purge_import_batches'")
    op.drop_constraint(op.f("ck_jobs_kind_known"), "jobs", type_="check")
    op.create_check_constraint(op.f("ck_jobs_kind_known"), "jobs", f"kind IN ({KINDS})")
    op.drop_column("import_batch_items", "claimed_at")
