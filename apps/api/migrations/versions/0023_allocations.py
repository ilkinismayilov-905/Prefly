"""allocations: quantities between order, delivery and invoice lines (B-37a)

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-18 22:24:00.770944

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0023"
down_revision: str | Sequence[str] | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Legacy packages had one invoice, at most one PO and one delivery note: allocate every line
# of the newest invoice version to the order line of the same product, backed by the line of
# the newest delivery version (if any), pinned to the current package version.
# Idempotent: an invoice line that already has any allocation (even released) is skipped.
# Units are copied, never converted: a line whose units differ is left for matching to flag.
BACKFILL = sa.text("""
INSERT INTO allocations (id, company_id, package_id, package_version, order_line_id,
                         delivery_line_id, invoice_line_id, qty, unit, status)
SELECT gen_random_uuid(), p.company_id, p.id, p.version, ol.id, dl.id, il.id, il.qty,
       coalesce(ol.unit, il.unit), 'active'
FROM invoice_packages p
JOIN order_lines ol ON ol.order_id = p.order_id
JOIN documents di ON di.package_id = p.id AND di.type = 'invoice'
JOIN LATERAL (SELECT v.id FROM document_versions v WHERE v.document_id = di.id
              ORDER BY v.version_no DESC LIMIT 1) vi ON true
JOIN extracted_invoices ei ON ei.document_version_id = vi.id
JOIN extracted_invoice_lines il
  ON il.extracted_invoice_id = ei.id AND il.product_code = ol.product_code
LEFT JOIN LATERAL (
  SELECT x.id FROM documents dd
  JOIN LATERAL (SELECT v.id FROM document_versions v WHERE v.document_id = dd.id
                ORDER BY v.version_no DESC LIMIT 1) vd ON true
  JOIN delivery_notes dn ON dn.document_version_id = vd.id
  JOIN delivery_note_lines x ON x.delivery_note_id = dn.id AND x.product_code = ol.product_code
  WHERE dd.package_id = p.id AND dd.type = 'delivery'
) dl ON true
WHERE p.order_id IS NOT NULL AND p.deleted_at IS NULL AND il.qty IS NOT NULL
  AND (ol.unit IS NULL OR il.unit IS NULL OR ol.unit = il.unit)
  AND NOT EXISTS (SELECT 1 FROM allocations a WHERE a.invoice_line_id = il.id)
""")


def upgrade() -> None:
    """Upgrade schema."""
    # same-tenant FKs need (id, company_id) unique on the referenced lines first
    op.create_unique_constraint(
        op.f("uq_delivery_note_lines_id_company_id"), "delivery_note_lines", ["id", "company_id"]
    )
    op.create_unique_constraint(
        op.f("uq_extracted_invoice_lines_id_company_id"),
        "extracted_invoice_lines",
        ["id", "company_id"],
    )
    op.create_unique_constraint(
        op.f("uq_order_lines_id_company_id"), "order_lines", ["id", "company_id"]
    )
    op.create_table(
        "allocations",
        sa.Column("package_id", sa.Uuid(), nullable=False),
        sa.Column("package_version", sa.Integer(), nullable=False),
        sa.Column("order_line_id", sa.Uuid(), nullable=False),
        sa.Column("delivery_line_id", sa.Uuid(), nullable=True),
        sa.Column("invoice_line_id", sa.Uuid(), nullable=False),
        sa.Column("qty", sa.Numeric(precision=18, scale=3), nullable=False),
        sa.Column("unit", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), server_default="active", nullable=False),
        sa.Column("superseded_by_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'released', 'superseded')",
            name=op.f("ck_allocations_status_known"),
        ),
        sa.CheckConstraint(
            "superseded_by_id IS NULL OR (status = 'superseded' AND superseded_by_id <> id)",
            name=op.f("ck_allocations_superseded_by_only_when_superseded"),
        ),
        sa.CheckConstraint(
            "package_version >= 1", name=op.f("ck_allocations_package_version_positive")
        ),
        sa.CheckConstraint("qty > 0", name=op.f("ck_allocations_qty_positive")),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_allocations_company_id_companies")
        ),
        sa.ForeignKeyConstraint(
            ["delivery_line_id", "company_id"],
            ["delivery_note_lines.id", "delivery_note_lines.company_id"],
            name=op.f("fk_allocations_delivery_line_id_delivery_note_lines"),
        ),
        sa.ForeignKeyConstraint(
            ["invoice_line_id", "company_id"],
            ["extracted_invoice_lines.id", "extracted_invoice_lines.company_id"],
            name=op.f("fk_allocations_invoice_line_id_extracted_invoice_lines"),
        ),
        sa.ForeignKeyConstraint(
            ["order_line_id", "company_id"],
            ["order_lines.id", "order_lines.company_id"],
            name=op.f("fk_allocations_order_line_id_order_lines"),
        ),
        sa.ForeignKeyConstraint(
            ["package_id", "company_id"],
            ["invoice_packages.id", "invoice_packages.company_id"],
            name=op.f("fk_allocations_package_id_invoice_packages"),
        ),
        sa.ForeignKeyConstraint(
            ["superseded_by_id", "company_id"],
            ["allocations.id", "allocations.company_id"],
            name=op.f("fk_allocations_superseded_by_id_allocations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_allocations")),
        sa.UniqueConstraint("id", "company_id", name=op.f("uq_allocations_id_company_id")),
    )
    op.create_index(op.f("ix_allocations_company_id"), "allocations", ["company_id"], unique=False)
    op.create_index(
        "ix_allocations_package_id_status", "allocations", ["package_id", "status"], unique=False
    )
    op.create_index(
        "uq_allocations_active_lines",
        "allocations",
        ["invoice_line_id", "order_line_id", "delivery_line_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "uq_allocations_active_lines_no_delivery",
        "allocations",
        ["invoice_line_id", "order_line_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active' AND delivery_line_id IS NULL"),
    )
    op.execute(BACKFILL)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "uq_allocations_active_lines_no_delivery",
        table_name="allocations",
        postgresql_where=sa.text("status = 'active' AND delivery_line_id IS NULL"),
    )
    op.drop_index(
        "uq_allocations_active_lines",
        table_name="allocations",
        postgresql_where=sa.text("status = 'active'"),
    )
    op.drop_index("ix_allocations_package_id_status", table_name="allocations")
    op.drop_index(op.f("ix_allocations_company_id"), table_name="allocations")
    op.drop_table("allocations")
    op.drop_constraint(op.f("uq_order_lines_id_company_id"), "order_lines", type_="unique")
    op.drop_constraint(
        op.f("uq_extracted_invoice_lines_id_company_id"), "extracted_invoice_lines", type_="unique"
    )
    op.drop_constraint(
        op.f("uq_delivery_note_lines_id_company_id"), "delivery_note_lines", type_="unique"
    )
