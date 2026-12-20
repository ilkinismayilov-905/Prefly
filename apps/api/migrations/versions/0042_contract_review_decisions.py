"""contract review decisions

Revision ID: 0042
Revises: 0041
Create Date: 2026-12-21 01:47:44.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0042"
down_revision: str | Sequence[str] | None = "0041"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("contract_review_items", sa.Column("page", sa.Integer(), nullable=True))
    op.add_column("contract_review_items", sa.Column("quote", sa.Text(), nullable=True))
    op.add_column("contract_review_items", sa.Column("proposed_value", sa.Text(), nullable=True))
    op.add_column("contract_review_items", sa.Column("decided_by", sa.Uuid(), nullable=True))
    op.add_column(
        "contract_review_items",
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("contract_review_items", sa.Column("decision_note", sa.Text(), nullable=True))
    op.drop_constraint(
        op.f("ck_contract_review_items_status_known"),
        "contract_review_items",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_contract_review_items_status_known"),
        "contract_review_items",
        "status IN ('OPEN', 'ACCEPTED', 'DISMISSED')",
    )
    op.create_check_constraint(
        op.f("ck_contract_review_items_page_positive"),
        "contract_review_items",
        "page IS NULL OR page >= 1",
    )
    op.create_check_constraint(
        op.f("ck_contract_review_items_decision_note_length"),
        "contract_review_items",
        "decision_note IS NULL OR length(decision_note) <= 500",
    )
    op.create_check_constraint(
        op.f("ck_contract_review_items_decision_timestamp_matches_status"),
        "contract_review_items",
        "(status = 'OPEN') = (decided_at IS NULL)",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        op.f("ck_contract_review_items_decision_timestamp_matches_status"),
        "contract_review_items",
        type_="check",
    )
    op.drop_constraint(
        op.f("ck_contract_review_items_decision_note_length"),
        "contract_review_items",
        type_="check",
    )
    op.drop_constraint(
        op.f("ck_contract_review_items_page_positive"),
        "contract_review_items",
        type_="check",
    )
    op.drop_constraint(
        op.f("ck_contract_review_items_status_known"),
        "contract_review_items",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_contract_review_items_status_known"),
        "contract_review_items",
        "status IN ('OPEN', 'DISMISSED')",
    )
    op.drop_column("contract_review_items", "decision_note")
    op.drop_column("contract_review_items", "decided_at")
    op.drop_column("contract_review_items", "decided_by")
    op.drop_column("contract_review_items", "proposed_value")
    op.drop_column("contract_review_items", "quote")
    op.drop_column("contract_review_items", "page")
