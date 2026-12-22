"""receivable reminder job kind

Revision ID: 0045
Revises: 0044
Create Date: 2026-12-23 01:25:17.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0045"
down_revision: str | Sequence[str] | None = "0044"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = (
    "'extract_document', 'create_package', 'purge_upload_sessions', "
    "'process_import_batch', 'purge_import_batches', 'inbound_process', "
    "'purge_inbound_raw'"
)


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint(op.f("ck_jobs_kind_known"), "jobs", type_="check")
    op.create_check_constraint(
        op.f("ck_jobs_kind_known"), "jobs", f"kind IN ({OLD}, 'receivable_reminder')"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM jobs WHERE kind = 'receivable_reminder'")
    op.drop_constraint(op.f("ck_jobs_kind_known"), "jobs", type_="check")
    op.create_check_constraint(op.f("ck_jobs_kind_known"), "jobs", f"kind IN ({OLD})")
