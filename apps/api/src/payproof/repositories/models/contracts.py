import datetime as dt
import uuid

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from payproof.repositories.orm import Base, TenantEntity


class CustomerContract(TenantEntity, Base):
    __tablename__ = "customer_contracts"
    __table_args__ = (
        UniqueConstraint("customer_id", "version"),
        UniqueConstraint("id", "company_id", name="uq_customer_contracts_id_company"),
        # customer must belong to the same company as the contract
        ForeignKeyConstraint(
            ["customer_id", "company_id"], ["customers.id", "customers.company_id"]
        ),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint("status IN ('ACTIVE', 'SUPERSEDED')", name="status_known"),
        CheckConstraint(
            "effective_to IS NULL OR effective_to > effective_from",
            name="effective_dates_order",
        ),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_format"),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column()
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text)
    effective_from: Mapped[dt.date] = mapped_column(Date)
    effective_to: Mapped[dt.date | None] = mapped_column(Date, default=None)
    storage_key: Mapped[str | None] = mapped_column(Text, default=None)
    sha256: Mapped[str] = mapped_column(Text)
    filename: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(Text)
    uploaded_by: Mapped[uuid.UUID] = mapped_column()
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
