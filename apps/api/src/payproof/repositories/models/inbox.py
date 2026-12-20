import datetime as dt
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from payproof.repositories.orm import Base, TenantEntity, same_tenant_fk, tenant_key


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


class InboxMessage(TenantEntity, Base):
    """Inbound email receipt (B-43a), deduplicated per event, Message-ID, and fingerprint."""

    __tablename__ = "inbound_messages"
    __table_args__ = (
        tenant_key(),
        same_tenant_fk("alias_id", "inbox_aliases"),
        CheckConstraint("provider <> ''", name="provider_not_empty"),
        CheckConstraint("provider_event_id <> ''", name="provider_event_id_not_empty"),
        CheckConstraint("message_id <> ''", name="message_id_not_empty"),
        CheckConstraint(
            "attachments_fingerprint IS NULL OR attachments_fingerprint ~ '^[0-9a-f]{64}$'",
            name="attachments_fingerprint_format",
        ),
        CheckConstraint("status IN ('RECEIVED')", name="status_known"),
        UniqueConstraint("company_id", "provider", "provider_event_id"),
        UniqueConstraint("company_id", "provider", "message_id"),
        Index(
            "uq_inbound_messages_company_provider_fingerprint",
            "company_id",
            "provider",
            "attachments_fingerprint",
            unique=True,
            postgresql_where=text("attachments_fingerprint IS NOT NULL"),
        ),
    )

    alias_id: Mapped[uuid.UUID] = mapped_column()
    provider: Mapped[str] = mapped_column(String(32))
    provider_event_id: Mapped[str] = mapped_column(String(128))
    message_id: Mapped[str] = mapped_column(String(512))
    attachments_fingerprint: Mapped[str | None] = mapped_column(String(64), default=None)
    sender: Mapped[str | None] = mapped_column(String(320), default=None)
    received_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(
        String(16), default="RECEIVED", server_default=text("'RECEIVED'")
    )


class InboundAttachment(TenantEntity, Base):
    """Inbound email attachment metadata (B-43a)."""

    __tablename__ = "inbound_attachments"
    __table_args__ = (
        same_tenant_fk("inbound_message_id", "inbound_messages"),
        CheckConstraint("position >= 0", name="position_not_negative"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_format"),
        CheckConstraint("size_bytes >= 0", name="size_not_negative"),
        UniqueConstraint("inbound_message_id", "position"),
    )

    inbound_message_id: Mapped[uuid.UUID] = mapped_column()
    position: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(128))
    size_bytes: Mapped[int] = mapped_column(Integer)
