"""inbound raw mail retention purge job kind (B-43b)

Revision ID: 0038
Revises: 0037
Create Date: 2026-12-20 10:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0038"
down_revision: str | Sequence[str] | None = "0037"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = (
    "'extract_document', 'create_package', 'purge_upload_sessions', "
    "'process_import_batch', 'purge_import_batches', 'inbound_process'"
)


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint(op.f("ck_jobs_kind_known"), "jobs", type_="check")
    op.create_check_constraint(
        op.f("ck_jobs_kind_known"), "jobs", f"kind IN ({OLD}, 'purge_inbound_raw')"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM jobs WHERE kind = 'purge_inbound_raw'")
    op.drop_constraint(op.f("ck_jobs_kind_known"), "jobs", type_="check")
    op.create_check_constraint(op.f("ck_jobs_kind_known"), "jobs", f"kind IN ({OLD})")
