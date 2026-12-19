"""package_orders: several orders and delivery/order documents per package (S-37)

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-18 23:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0024"
down_revision: str | Sequence[str] | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Every legacy package with a linked order gets that order as its (only) row. Idempotent:
# an existing (package, order) row is left alone. `linked_by` keeps the human confirmer.
BACKFILL = sa.text("""
INSERT INTO package_orders (id, company_id, package_id, order_id, linked_by)
SELECT gen_random_uuid(), p.company_id, p.id, p.order_id, p.link_confirmed_by
FROM invoice_packages p
WHERE p.order_id IS NOT NULL
ON CONFLICT (package_id, order_id) DO NOTHING
""")


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "package_orders",
        sa.Column("package_id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("linked_by", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_package_orders_company_id_companies")
        ),
        sa.ForeignKeyConstraint(
            ["linked_by", "company_id"],
            ["memberships.user_id", "memberships.company_id"],
            name=op.f("fk_package_orders_linked_by_memberships"),
        ),
        sa.ForeignKeyConstraint(
            ["order_id", "company_id"],
            ["orders.id", "orders.company_id"],
            name=op.f("fk_package_orders_order_id_orders"),
        ),
        sa.ForeignKeyConstraint(
            ["package_id", "company_id"],
            ["invoice_packages.id", "invoice_packages.company_id"],
            name=op.f("fk_package_orders_package_id_invoice_packages"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_package_orders")),
        sa.UniqueConstraint("id", "company_id", name=op.f("uq_package_orders_id_company_id")),
        sa.UniqueConstraint(
            "package_id", "order_id", name=op.f("uq_package_orders_package_id_order_id")
        ),
    )
    op.create_index(
        op.f("ix_package_orders_company_id"), "package_orders", ["company_id"], unique=False
    )
    op.execute(BACKFILL)
    op.drop_constraint(op.f("uq_documents_package_id_type"), "documents", type_="unique")
    op.create_index(
        "uq_documents_package_invoice",
        "documents",
        ["package_id"],
        unique=True,
        postgresql_where=sa.text("type = 'invoice'"),
    )


def downgrade() -> None:
    """Downgrade schema. Fails on purpose while a package holds two documents of one type:
    folding them would lose a document."""
    op.drop_index(
        "uq_documents_package_invoice",
        table_name="documents",
        postgresql_where=sa.text("type = 'invoice'"),
    )
    op.create_unique_constraint(
        op.f("uq_documents_package_id_type"), "documents", ["package_id", "type"]
    )
    op.drop_index(op.f("ix_package_orders_company_id"), table_name="package_orders")
    op.drop_table("package_orders")
