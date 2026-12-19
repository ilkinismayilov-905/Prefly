"""intake classification: kind, facts and confirmed package per session file (B-39b)

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-19 09:28:10.520504

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0028"
down_revision: str | Sequence[str] | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "upload_session_files"
KINDS = "('INVOICE', 'ORDER', 'DELIVERY_NOTE', 'ATTACHMENT', 'UNKNOWN')"
CHECKS = {
    "kind_known": f"kind IN {KINDS}",
    "suggested_kind_known": f"suggested_kind IN {KINDS}",
    "kind_source_known": "kind_source IN ('FILE_NAME', 'TEXT', 'MANUAL')",
    "only_clean_classified": "kind IS NULL OR status = 'CLEAN'",
    "source_needs_kind": "kind_source IS NULL OR kind IS NOT NULL",
    "package_needs_kind": "package_id IS NULL OR kind IS NOT NULL",
}


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(TABLE, sa.Column("kind", sa.Text(), nullable=True))
    op.add_column(TABLE, sa.Column("kind_source", sa.Text(), nullable=True))
    op.add_column(TABLE, sa.Column("suggested_kind", sa.Text(), nullable=True))
    op.add_column(TABLE, sa.Column("facts", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column(TABLE, sa.Column("package_id", sa.Uuid(), nullable=True))
    # same company only: the package key is (id, company_id)
    op.create_foreign_key(
        op.f("fk_upload_session_files_package_id_invoice_packages"),
        TABLE,
        "invoice_packages",
        ["package_id", "company_id"],
        ["id", "company_id"],
    )
    for name, condition in CHECKS.items():
        op.create_check_constraint(op.f(f"ck_upload_session_files_{name}"), TABLE, condition)


def downgrade() -> None:
    """Downgrade schema."""
    for name in CHECKS:
        op.drop_constraint(op.f(f"ck_upload_session_files_{name}"), TABLE, type_="check")
    op.drop_constraint(
        op.f("fk_upload_session_files_package_id_invoice_packages"), TABLE, type_="foreignkey"
    )
    for column in ("package_id", "facts", "suggested_kind", "kind_source", "kind"):
        op.drop_column(TABLE, column)
