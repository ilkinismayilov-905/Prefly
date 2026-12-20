from sqlalchemy import Boolean, CheckConstraint, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from payproof.repositories.orm import Base, TenantEntity, tenant_key


class InboxAlias(TenantEntity, Base):
    """Per-company inbound email alias (B-43a): globally unique 12-char token,
    with at most one active alias per company while older rotated aliases remain stored."""

    __tablename__ = "inbox_aliases"
    __table_args__ = (
        tenant_key(),
        UniqueConstraint("alias"),
        CheckConstraint(
            "alias ~ '^[abcdefghjkmnpqrstuvwxyz23456789]{12}$'",
            name="alias_format",
        ),
        Index(
            "uq_inbox_aliases_company_active",
            "company_id",
            unique=True,
            postgresql_where=text("active"),
        ),
    )

    alias: Mapped[str] = mapped_column(String(12))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
