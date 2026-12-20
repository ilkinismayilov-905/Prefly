"""inbound messages and attachments (B-43a slice 2b) - revision 0034, revises 0033."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0034"
down_revision: str | Sequence[str] | None = "0033"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
FP_IDX = "uq_inbound_messages_company_provider_fingerprint"
FP_WHERE = sa.text("attachments_fingerprint IS NOT NULL")


def upgrade() -> None:
    tz = sa.DateTime(timezone=True)
    op.create_table(
        "inbound_messages",
        sa.Column("alias_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("provider_event_id", sa.String(128), nullable=False),
        sa.Column("message_id", sa.String(512), nullable=False),
        sa.Column("attachments_fingerprint", sa.String(64), nullable=True),
        sa.Column("sender", sa.String(320), nullable=True),
        sa.Column("received_at", tz, nullable=False),
        sa.Column("status", sa.String(16), server_default=sa.text("'RECEIVED'"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", tz, server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", tz, server_default=sa.text("now()"), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("provider <> ''", name=op.f("ck_inbound_messages_provider_not_empty")),
        sa.CheckConstraint(
            "provider_event_id <> ''", name=op.f("ck_inbound_messages_provider_event_id_not_empty")
        ),
        sa.CheckConstraint(
            "message_id <> ''", name=op.f("ck_inbound_messages_message_id_not_empty")
        ),
        sa.CheckConstraint(
            "attachments_fingerprint IS NULL OR attachments_fingerprint ~ '^[0-9a-f]{64}$'",
            name=op.f("ck_inbound_messages_attachments_fingerprint_format"),
        ),
        sa.CheckConstraint("status IN ('RECEIVED')", name=op.f("ck_inbound_messages_status_known")),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_inbound_messages_company_id_companies")
        ),
        sa.ForeignKeyConstraint(
            ["alias_id", "company_id"],
            ["inbox_aliases.id", "inbox_aliases.company_id"],
            name=op.f("fk_inbound_messages_alias_id_inbox_aliases"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inbound_messages")),
        sa.UniqueConstraint("id", "company_id", name=op.f("uq_inbound_messages_id_company_id")),
        sa.UniqueConstraint(
            "company_id",
            "provider",
            "provider_event_id",
            name=op.f("uq_inbound_messages_company_id_provider_provider_event_id"),
        ),
        sa.UniqueConstraint(
            "company_id",
            "provider",
            "message_id",
            name=op.f("uq_inbound_messages_company_id_provider_message_id"),
        ),
    )
    op.create_index(op.f("ix_inbound_messages_company_id"), "inbound_messages", ["company_id"])
    op.create_index(
        FP_IDX,
        "inbound_messages",
        ["company_id", "provider", "attachments_fingerprint"],
        unique=True,
        postgresql_where=FP_WHERE,
    )
    op.create_table(
        "inbound_attachments",
        sa.Column("inbound_message_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(128), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", tz, server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", tz, server_default=sa.text("now()"), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "position >= 0", name=op.f("ck_inbound_attachments_position_not_negative")
        ),
        sa.CheckConstraint(
            "sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_inbound_attachments_sha256_format")
        ),
        sa.CheckConstraint(
            "size_bytes >= 0", name=op.f("ck_inbound_attachments_size_not_negative")
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_inbound_attachments_company_id_companies"),
        ),
        sa.ForeignKeyConstraint(
            ["inbound_message_id", "company_id"],
            ["inbound_messages.id", "inbound_messages.company_id"],
            name=op.f("fk_inbound_attachments_inbound_message_id_inbound_messages"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inbound_attachments")),
        sa.UniqueConstraint(
            "inbound_message_id",
            "position",
            name=op.f("uq_inbound_attachments_inbound_message_id_position"),
        ),
    )
    op.create_index(
        op.f("ix_inbound_attachments_company_id"), "inbound_attachments", ["company_id"]
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_inbound_attachments_company_id"), table_name="inbound_attachments")
    op.drop_table("inbound_attachments")
    op.drop_index(FP_IDX, table_name="inbound_messages", postgresql_where=FP_WHERE)
    op.drop_index(op.f("ix_inbound_messages_company_id"), table_name="inbound_messages")
    op.drop_table("inbound_messages")
