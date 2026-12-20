import datetime as dt
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from payproof.repositories.orm import Base, TenantEntity


class ContractReviewItem(TenantEntity, Base):
    __tablename__ = "contract_review_items"
    __table_args__ = (
        # customer and contract must belong to the same company as the review item
        ForeignKeyConstraint(
            ["customer_id", "company_id"], ["customers.id", "customers.company_id"]
        ),
        ForeignKeyConstraint(
            ["contract_id", "company_id"],
            ["customer_contracts.id", "customer_contracts.company_id"],
        ),
        CheckConstraint("reason IN ('CONFLICT', 'EXPIRED')", name="reason_known"),
        CheckConstraint("length(value) > 0", name="value_nonempty"),
        CheckConstraint("status IN ('OPEN', 'ACCEPTED', 'DISMISSED')", name="status_known"),
        CheckConstraint("page IS NULL OR page >= 1", name="page_positive"),
        CheckConstraint(
            "decision_note IS NULL OR length(decision_note) <= 500",
            name="decision_note_length",
        ),
        CheckConstraint(
            "(status = 'OPEN') = (decided_at IS NULL)",
            name="decision_timestamp_matches_status",
        ),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column()
    contract_id: Mapped[uuid.UUID] = mapped_column()
    reason: Mapped[str] = mapped_column(Text)
    kind: Mapped[str | None] = mapped_column(Text, default=None)
    value: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="OPEN", server_default="OPEN")
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    page: Mapped[int | None] = mapped_column(Integer, default=None)
    quote: Mapped[str | None] = mapped_column(Text, default=None)
    proposed_value: Mapped[str | None] = mapped_column(Text, default=None)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(default=None)
    decided_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    decision_note: Mapped[str | None] = mapped_column(Text, default=None)
