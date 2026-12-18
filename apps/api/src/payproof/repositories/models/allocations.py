import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, Index, Integer, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from payproof.domain.allocations import AllocationStatus
from payproof.repositories.orm import QTY, Base, TenantEntity, one_of, same_tenant_fk, tenant_key

_ACTIVE = text("status = 'active'")


class Allocation(TenantEntity, Base):
    """Quantity of an order line billed by an invoice line, backed by a delivery line.

    Pinned to the package version that made it; rows are never edited into another version:
    a new version supersedes them. `unit` is copied, never converted (no unit is assumed).
    """

    __tablename__ = "allocations"
    __table_args__ = (
        tenant_key(),
        same_tenant_fk("package_id", "invoice_packages"),
        same_tenant_fk("order_line_id", "order_lines"),
        same_tenant_fk("delivery_line_id", "delivery_note_lines"),
        same_tenant_fk("invoice_line_id", "extracted_invoice_lines"),
        same_tenant_fk("superseded_by_id", "allocations"),
        one_of("status", AllocationStatus, "status_known"),
        CheckConstraint("qty > 0", name="qty_positive"),
        CheckConstraint("package_version >= 1", name="package_version_positive"),
        CheckConstraint(
            "superseded_by_id IS NULL OR (status = 'superseded' AND superseded_by_id <> id)",
            name="superseded_by_only_when_superseded",
        ),
        # a NULL delivery line is not unique by itself, so it gets its own index
        Index(
            "uq_allocations_active_lines",
            "invoice_line_id",
            "order_line_id",
            "delivery_line_id",
            unique=True,
            postgresql_where=_ACTIVE,
        ),
        Index(
            "uq_allocations_active_lines_no_delivery",
            "invoice_line_id",
            "order_line_id",
            unique=True,
            postgresql_where=text("status = 'active' AND delivery_line_id IS NULL"),
        ),
        Index("ix_allocations_package_id_status", "package_id", "status"),
    )

    package_id: Mapped[uuid.UUID] = mapped_column()
    package_version: Mapped[int] = mapped_column(Integer)
    order_line_id: Mapped[uuid.UUID] = mapped_column()
    delivery_line_id: Mapped[uuid.UUID | None] = mapped_column()
    invoice_line_id: Mapped[uuid.UUID] = mapped_column()
    qty: Mapped[Decimal] = mapped_column(QTY)
    unit: Mapped[str | None] = mapped_column(Text)  # NULL: the documents do not state it
    status: Mapped[str] = mapped_column(Text, server_default=AllocationStatus.ACTIVE.value)
    superseded_by_id: Mapped[uuid.UUID | None] = mapped_column()
