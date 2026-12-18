"""field quality: provenance and review reason of extracted fields (B-36)

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-18 14:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0022"
down_revision: str | Sequence[str] | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

T = "extracted_fields"
_CHECKS = {
    "source_type_known": "source_type IN ('pdf_text', 'ocr', 'llm', 'mock', 'manual')",
    "manual_iff_corrected": "(review_status = 'CORRECTED') = (source_type = 'manual')",
    "manual_has_no_adapter": "source_type <> 'manual' OR adapter_version IS NULL",
    "confidence_range": "confidence BETWEEN 0 AND 1",
    "review_reason_known": "review_reason IN "
    "('UNREADABLE', 'MISSING_EVIDENCE', 'CONTRADICTORY', 'PROVIDER_ERROR')",
    "review_reason_needs_review": "review_reason IS NULL OR review_status = 'REVIEW_REQUIRED'",
}


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(T, sa.Column("source_type", sa.Text(), nullable=True))
    op.add_column(T, sa.Column("adapter_version", sa.Text(), nullable=True))
    op.add_column(T, sa.Column("confidence", sa.Numeric(precision=4, scale=3), nullable=True))
    op.add_column(T, sa.Column("review_reason", sa.Text(), nullable=True))
    op.add_column(T, sa.Column("previous_value", sa.Text(), nullable=True))
    # existing rows: the adapter is unknown (adapter_version NULL), the source follows the file;
    # a correction was manual; before B-36 the only reason for review was an unread value
    op.execute(
        "UPDATE extracted_fields f SET source_type = CASE"
        " WHEN f.review_status = 'CORRECTED' THEN 'manual'"
        " WHEN v.source_kind = 'scan' THEN 'ocr' ELSE 'pdf_text' END"
        " FROM document_versions v WHERE v.id = f.document_version_id"
    )
    op.execute(
        "UPDATE extracted_fields SET review_reason = 'UNREADABLE'"
        " WHERE review_status = 'REVIEW_REQUIRED'"
    )
    op.alter_column(T, "source_type", nullable=False)
    # autogenerate does not see CHECK constraints
    for name, sql in _CHECKS.items():
        op.create_check_constraint(op.f(f"ck_{T}_{name}"), T, sql)


def downgrade() -> None:
    """Downgrade schema."""
    for name in _CHECKS:
        op.drop_constraint(op.f(f"ck_{T}_{name}"), T, type_="check")
    for column in ("previous_value", "review_reason", "confidence", "adapter_version"):
        op.drop_column(T, column)
    op.drop_column(T, "source_type")
