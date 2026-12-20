"""inbound mail processing schema (B-43b) - revision 0035, revises 0034."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0035"
down_revision: str | Sequence[str] | None = "0034"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_STATUS_CHECK = "status IN ('RECEIVED')"
NEW_STATUS_CHECK = (
    "status IN ('RECEIVED', 'PROCESSING', 'PROCESSED', 'NEEDS_REVIEW', 'REJECTED', 'FAILED')"
)
SCAN_STATUS_CHECK = "scan_status IN ('PENDING_SCAN', 'CLEAN', 'QUARANTINED', 'REJECTED')"
SCAN_REASON_CHECK = "(scan_status IN ('QUARANTINED', 'REJECTED')) = (scan_reason IS NOT NULL)"
STORAGE_ONLY_CLEAN_CHECK = "storage_key IS NULL OR scan_status = 'CLEAN'"
CLEAN_REQUIRES_STORAGE_CHECK = "scan_status <> 'CLEAN' OR storage_key IS NOT NULL"


def upgrade() -> None:
    tz = sa.DateTime(timezone=True)
    op.drop_constraint(
        op.f("ck_inbound_messages_status_known"), "inbound_messages", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_inbound_messages_status_known"), "inbound_messages", NEW_STATUS_CHECK
    )

    op.add_column(
        "inbound_attachments",
        sa.Column(
            "scan_status",
            sa.String(16),
            server_default=sa.text("'PENDING_SCAN'"),
            nullable=False,
        ),
    )
    op.add_column("inbound_attachments", sa.Column("scan_reason", sa.String(32), nullable=True))
    op.add_column("inbound_attachments", sa.Column("storage_key", sa.String(512), nullable=True))
    op.add_column(
        "inbound_attachments",
        sa.Column(
            "retention_until",
            tz,
            server_default=sa.text("(now() + interval '30 days')"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        op.f("ck_inbound_attachments_scan_status_known"),
        "inbound_attachments",
        SCAN_STATUS_CHECK,
    )
    op.create_check_constraint(
        op.f("ck_inbound_attachments_scan_reason_matches_status"),
        "inbound_attachments",
        SCAN_REASON_CHECK,
    )
    op.create_check_constraint(
        op.f("ck_inbound_attachments_storage_key_only_when_clean"),
        "inbound_attachments",
        STORAGE_ONLY_CLEAN_CHECK,
    )
    op.create_check_constraint(
        op.f("ck_inbound_attachments_clean_requires_storage_key"),
        "inbound_attachments",
        CLEAN_REQUIRES_STORAGE_CHECK,
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_inbound_attachments_clean_requires_storage_key"),
        "inbound_attachments",
        type_="check",
    )
    op.drop_constraint(
        op.f("ck_inbound_attachments_storage_key_only_when_clean"),
        "inbound_attachments",
        type_="check",
    )
    op.drop_constraint(
        op.f("ck_inbound_attachments_scan_reason_matches_status"),
        "inbound_attachments",
        type_="check",
    )
    op.drop_constraint(
        op.f("ck_inbound_attachments_scan_status_known"),
        "inbound_attachments",
        type_="check",
    )
    op.drop_column("inbound_attachments", "retention_until")
    op.drop_column("inbound_attachments", "storage_key")
    op.drop_column("inbound_attachments", "scan_reason")
    op.drop_column("inbound_attachments", "scan_status")

    op.drop_constraint(
        op.f("ck_inbound_messages_status_known"), "inbound_messages", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_inbound_messages_status_known"), "inbound_messages", OLD_STATUS_CHECK
    )
