import datetime as dt
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from payproof.domain.enums import Currency
from payproof.repositories.orm import (
    Base,
    TenantEntity,
    member_fk,
    one_of,
    same_tenant_fk,
    tenant_key,
)

# shortcut: mirrors `OrderLink.method` in openapi.yaml; move to domain.enums when B-16 code
# branches on it
LINK_METHODS = ("exact_id", "human")


class InvoicePackage(TenantEntity, Base):
    """One invoice with its documents; `version` bumps on every material change."""

    __tablename__ = "invoice_packages"
    __table_args__ = (
        # a soft-deleted package must not keep its invoice number (re-upload after delete)
        Index(
            "uq_invoice_packages_live_invoice_number",
            "company_id",
            "customer_id",
            "invoice_number",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        # the same number written differently is the same invoice (race-proof backstop of B-35b)
        Index(
            "uq_invoice_packages_live_invoice_number_norm",
            "company_id",
            "customer_id",
            "invoice_number_norm",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        tenant_key(),
        UniqueConstraint("id", "customer_id", "company_id"),  # validation runs pin the customer
        same_tenant_fk("customer_id", "customers"),
        same_tenant_fk("order_id", "orders"),
        member_fk("owner_id"),
        member_fk("link_confirmed_by"),
        member_fk("signature_reviewed_by"),
        one_of("currency", Currency, "currency_known"),
        one_of("link_method", LINK_METHODS, "link_method_known"),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint("(order_id IS NULL) = (link_method IS NULL)", name="link_has_method"),
        # a human link names who confirmed it; an exact-ID link is automatic
        CheckConstraint(
            "(coalesce(link_method, '') = 'human') = (link_confirmed_by IS NOT NULL)",
            name="human_link_confirmed",
        ),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column()
    # NULL until extraction: the package is created from uploaded files (openapi createPackage)
    invoice_number: Mapped[str | None] = mapped_column(Text)
    # comparison key of invoice_number (domain.duplicate_norm): "INV-001" and "inv 001" collide
    invoice_number_norm: Mapped[str | None] = mapped_column(Text)
    currency: Mapped[str | None] = mapped_column(String(3))
    invoice_date: Mapped[dt.date | None] = mapped_column(Date)
    owner_id: Mapped[uuid.UUID] = mapped_column()
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    order_id: Mapped[uuid.UUID | None] = mapped_column()
    link_method: Mapped[str | None] = mapped_column(Text)
    link_confirmed_by: Mapped[uuid.UUID | None] = mapped_column()
    signature_reviewed_by: Mapped[uuid.UUID | None] = mapped_column()
    processing: Mapped[bool] = mapped_column(Boolean, server_default=false())
    problem_since: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class PackageOrder(TenantEntity, Base):
    """Every order the package bills (S-37). `invoice_packages.order_id` stays the primary
    one (single-order clients read it); readers take the union, so a legacy package without
    a row here still has its order."""

    __tablename__ = "package_orders"
    __table_args__ = (
        UniqueConstraint("package_id", "order_id"),
        tenant_key(),
        same_tenant_fk("package_id", "invoice_packages"),
        same_tenant_fk("order_id", "orders"),
        member_fk("linked_by"),
    )

    package_id: Mapped[uuid.UUID] = mapped_column()
    order_id: Mapped[uuid.UUID] = mapped_column()
    linked_by: Mapped[uuid.UUID | None] = mapped_column()  # NULL: exact-PO link or backfill
