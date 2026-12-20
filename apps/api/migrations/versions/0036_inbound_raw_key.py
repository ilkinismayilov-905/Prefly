"""inbound message raw MIME storage key (B-43b) - revision 0036, revises 0035."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0036"
down_revision: str | Sequence[str] | None = "0035"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RAW_KEY_CHECK = "raw_key IS NULL OR (raw_key LIKE 'inbound-raw/%' AND length(raw_key) <= 512)"


def upgrade() -> None:
    op.add_column("inbound_messages", sa.Column("raw_key", sa.String(512), nullable=True))
    op.create_check_constraint(
        op.f("ck_inbound_messages_raw_key_format"),
        "inbound_messages",
        RAW_KEY_CHECK,
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_inbound_messages_raw_key_format"),
        "inbound_messages",
        type_="check",
    )
    op.drop_column("inbound_messages", "raw_key")
