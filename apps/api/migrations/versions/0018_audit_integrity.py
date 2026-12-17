"""audit integrity

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-17 10:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0018"
down_revision: str | Sequence[str] | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # NOT VALID: enforced for every new row; older rows (e.g. a dev DB seeded before this) are
    # not rewritten, because audit_events is append-only (0013's trigger rejects UPDATE)
    op.execute(
        "ALTER TABLE audit_events ADD CONSTRAINT ck_audit_events_correlation_present "
        "CHECK (length(coalesce(correlation_id, '')) > 0) NOT VALID"  # NULL fails too
    )
    op.execute(
        "ALTER TABLE audit_events ADD CONSTRAINT ck_audit_events_package_version_paired "
        "CHECK ((package_id IS NULL) = (package_version IS NULL)) NOT VALID"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        op.f("ck_audit_events_package_version_paired"), "audit_events", type_="check"
    )
    op.drop_constraint(op.f("ck_audit_events_correlation_present"), "audit_events", type_="check")
