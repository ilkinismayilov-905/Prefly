import datetime as dt
import uuid

from sqlalchemy import CheckConstraint, DateTime, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from payproof.repositories.orm import Base, TenantEntity, member_fk, same_tenant_fk, tenant_key


class DuplicateDismissal(TenantEntity, Base):
    """Why a possible similarity is a legitimate difference (one live row per package).

    Only soft matches can be dismissed; a hard conflict (same file / same invoice number) cannot.
    A new reason replaces the row (the earlier ones stay in the audit log).
    """

    __tablename__ = "duplicate_dismissals"
    __table_args__ = (
        tenant_key(),
        UniqueConstraint("package_id"),
        same_tenant_fk("package_id", "invoice_packages"),
        member_fk("dismissed_by"),
        CheckConstraint("length(reason) BETWEEN 10 AND 500", name="reason_length"),
    )

    package_id: Mapped[uuid.UUID] = mapped_column()
    reason: Mapped[str] = mapped_column(Text)
    dismissed_by: Mapped[uuid.UUID] = mapped_column()
    dismissed_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
