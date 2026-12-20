import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from payproof.repositories.models.identity import VOEN_CHECK
from payproof.repositories.orm import Base, TenantEntity


class Customer(TenantEntity, Base):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("company_id", "external_id"),
        UniqueConstraint("id", "company_id"),  # target of same-tenant composite FKs
        CheckConstraint(VOEN_CHECK, name="voen_format"),
        Index("ix_customers_company_voen", "company_id", "voen"),
        CheckConstraint(
            "payment_term_days IS NULL OR payment_term_days BETWEEN 0 AND 365",
            name="payment_term_range",
        ),
    )

    name: Mapped[str] = mapped_column(Text)
    external_id: Mapped[str] = mapped_column(Text)
    voen: Mapped[str] = mapped_column(Text)
    contact_name: Mapped[str | None] = mapped_column(Text, default=None)
    contact_phone: Mapped[str | None] = mapped_column(Text, default=None)
    finance_email: Mapped[str | None] = mapped_column(Text, default=None)
    payment_term_days: Mapped[int | None] = mapped_column(Integer, default=None)
    archived_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class RequirementSet(TenantEntity, Base):
    """Immutable (DB trigger): a rule change is a new version, see ADR-0009."""

    __tablename__ = "requirement_sets"
    __table_args__ = (
        UniqueConstraint("customer_id", "version"),
        UniqueConstraint("id", "company_id"),  # tenant key: decisions point here (B-38a)
        # validation runs reference the rule set of the package's own customer
        UniqueConstraint("id", "customer_id", "company_id"),
        # customer must belong to the same company as the rule set
        ForeignKeyConstraint(
            ["customer_id", "company_id"], ["customers.id", "customers.company_id"]
        ),
        # approver must be a member of the same company (users are global)
        ForeignKeyConstraint(
            ["approved_by", "company_id"], ["memberships.user_id", "memberships.company_id"]
        ),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint("tolerance BETWEEN 0 AND 1", name="tolerance_range"),
        CheckConstraint(
            "price_tolerance IS NULL OR price_tolerance BETWEEN 0 AND 1",
            name="price_tolerance_range",
        ),
        CheckConstraint(
            "payment_term_days IS NULL OR payment_term_days BETWEEN 0 AND 365",
            name="payment_term_range",
        ),
        CheckConstraint("length(reason) > 0", name="reason_present"),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column()
    version: Mapped[int] = mapped_column(Integer)
    require_po: Mapped[bool] = mapped_column(Boolean)
    require_delivery: Mapped[bool] = mapped_column(Boolean)
    require_signature: Mapped[bool] = mapped_column(Boolean)
    tolerance: Mapped[Decimal] = mapped_column(Numeric(3, 2))
    price_tolerance: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), default=None)  # R-005
    payment_term_days: Mapped[int | None] = mapped_column(Integer, default=None)
    effective_from: Mapped[dt.date] = mapped_column(Date)
    approved_by: Mapped[uuid.UUID] = mapped_column()
    reason: Mapped[str] = mapped_column(Text)
