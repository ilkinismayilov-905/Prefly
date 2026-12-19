import datetime as dt
import uuid
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Index, Integer, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from payproof.domain.classification import DocKind, KindSource
from payproof.domain.intake import ScanReason, ScanStatus
from payproof.repositories.orm import (
    Base,
    TenantEntity,
    member_fk,
    one_of,
    same_tenant_fk,
    tenant_key,
)


class UploadSession(TenantEntity, Base):
    """Smart Upload intake (B-39a): a temporary basket of files owned by one member of one
    company until `expires_at`; nothing in it is a package document yet. `purged_at`: the
    cleanup job deleted its stored files."""

    __tablename__ = "upload_sessions"
    __table_args__ = (
        tenant_key(),
        member_fk("user_id"),
        Index(
            "ix_upload_sessions_expires_at",
            "expires_at",
            postgresql_where=text("purged_at IS NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column()
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    purged_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class UploadSessionFile(TenantEntity, Base):
    """One scanned file of a session. Only CLEAN files are stored (temporary key); a
    quarantined or rejected file keeps its metadata and reason, never its bytes."""

    __tablename__ = "upload_session_files"
    __table_args__ = (
        same_tenant_fk("session_id", "upload_sessions"),
        one_of("status", ScanStatus, "status_known"),
        one_of("reason", ScanReason, "reason_known"),
        CheckConstraint(
            "(status IN ('QUARANTINED', 'REJECTED')) = (reason IS NOT NULL)", name="reason_present"
        ),
        CheckConstraint("storage_key IS NULL OR status = 'CLEAN'", name="only_clean_stored"),
        CheckConstraint("size_bytes >= 0", name="size_not_negative"),
        Index("ix_upload_session_files_session_id", "session_id"),
        # B-39b classification: only a CLEAN file is classified; UNKNOWN has no source
        one_of("kind", DocKind, "kind_known"),
        one_of("suggested_kind", DocKind, "suggested_kind_known"),
        one_of("kind_source", KindSource, "kind_source_known"),
        CheckConstraint("kind IS NULL OR status = 'CLEAN'", name="only_clean_classified"),
        CheckConstraint("kind_source IS NULL OR kind IS NOT NULL", name="source_needs_kind"),
        CheckConstraint("package_id IS NULL OR kind IS NOT NULL", name="package_needs_kind"),
        same_tenant_fk("package_id", "invoice_packages"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column()
    file_name: Mapped[str] = mapped_column(Text)  # sanitized base name
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(Text)
    declared_mime: Mapped[str | None] = mapped_column(Text)
    detected_mime: Mapped[str | None] = mapped_column(Text)
    pages: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    storage_key: Mapped[str | None] = mapped_column(Text)
    purged_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    # B-39b: NULL kind = not classified yet; `facts` = identifiers and customer evidence
    kind: Mapped[str | None] = mapped_column(Text, default=None)
    kind_source: Mapped[str | None] = mapped_column(Text, default=None)
    suggested_kind: Mapped[str | None] = mapped_column(Text, default=None)
    facts: Mapped[dict[str, Any] | None] = mapped_column(JSONB, default=None)
    package_id: Mapped[uuid.UUID | None] = mapped_column(default=None)  # confirmed into
