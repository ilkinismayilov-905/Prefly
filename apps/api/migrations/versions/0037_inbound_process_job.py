"""inbound mail processing job kind (B-43b)

Revision ID: 0037
Revises: 0036
Create Date: 2026-12-20 09:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0037"
down_revision: str | Sequence[str] | None = "0036"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = (
    "'extract_document', 'create_package', 'purge_upload_sessions', "
    "'process_import_batch', 'purge_import_batches'"
)


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint(op.f("ck_jobs_kind_known"), "jobs", type_="check")
    op.create_check_constraint(
        op.f("ck_jobs_kind_known"), "jobs", f"kind IN ({OLD}, 'inbound_process')"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM jobs WHERE kind = 'inbound_process'")
    op.drop_constraint(op.f("ck_jobs_kind_known"), "jobs", type_="check")
    op.create_check_constraint(op.f("ck_jobs_kind_known"), "jobs", f"kind IN ({OLD})")
