import datetime as dt
import uuid

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from payproof.domain.import_batch import ItemReason, ItemStatus
from payproof.domain.intake import ScanReason
from payproof.repositories.orm import (
    Base,
    TenantEntity,
    member_fk,
    one_of,
    same_tenant_fk,
    tenant_key,
)

BATCH_SOURCES = ("UPLOAD", "SESSION")
ITEM_REASONS = (*ItemReason, *ScanReason)


class ImportBatch(TenantEntity, Base):
    """Bulk import (B-40a): the files of one bulk upload, all for one customer and one
    responsible person. Progress is computed from the items, never stored here."""

    __tablename__ = "import_batches"
    __table_args__ = (
        tenant_key(),
        member_fk("created_by"),
        member_fk("owner_id"),
        same_tenant_fk("customer_id", "customers"),
        same_tenant_fk("upload_session_id", "upload_sessions"),
        one_of("source", BATCH_SOURCES, "source_known"),
        CheckConstraint(
            "(source = 'SESSION') = (upload_session_id IS NOT NULL)", name="session_source"
        ),
    )

    created_by: Mapped[uuid.UUID] = mapped_column()
    customer_id: Mapped[uuid.UUID] = mapped_column()
    owner_id: Mapped[uuid.UUID] = mapped_column()
    source: Mapped[str] = mapped_column(Text)
    upload_session_id: Mapped[uuid.UUID | None] = mapped_column(default=None)


class ImportBatchItem(TenantEntity, Base):
    """One file of a batch (a loose file, an archive entry, or a refused archive). Only a
    scanned CLEAN file is stored; `import_key` makes adding the same file twice one item.
    `attempts`: processing runs so far, retries included (B-40b caps them)."""

    __tablename__ = "import_batch_items"
    __table_args__ = (
        same_tenant_fk("batch_id", "import_batches"),
        same_tenant_fk("package_id", "invoice_packages"),
        UniqueConstraint("batch_id", "import_key"),
        one_of("status", ItemStatus, "status_known"),
        one_of("reason", ITEM_REASONS, "reason_known"),
        CheckConstraint(
            "(status IN ('DUPLICATE', 'NEEDS_REVIEW', 'FAILED')) = (reason IS NOT NULL)",
            name="reason_present",
        ),
        CheckConstraint("(status = 'READY') = (package_id IS NOT NULL)", name="package_if_ready"),
        CheckConstraint(
            "status NOT IN ('QUEUED', 'PROCESSING') OR storage_key IS NOT NULL",
            name="open_is_stored",
        ),
        CheckConstraint("size_bytes >= 0 AND attempts >= 0", name="counts_not_negative"),
        Index("ix_import_batch_items_batch_id", "batch_id", "position"),
        Index(  # the tenant quota counts open items
            "ix_import_batch_items_open",
            "company_id",
            postgresql_where=text("status IN ('QUEUED', 'PROCESSING')"),
        ),
    )

    batch_id: Mapped[uuid.UUID] = mapped_column()
    position: Mapped[int] = mapped_column(Integer)  # order of arrival in the batch
    import_key: Mapped[str] = mapped_column(Text)
    file_name: Mapped[str] = mapped_column(Text)  # sanitized base name
    archive_name: Mapped[str | None] = mapped_column(Text, default=None)  # the ZIP it came from
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(Text)
    detected_mime: Mapped[str | None] = mapped_column(Text, default=None)
    status: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text, default=None)
    storage_key: Mapped[str | None] = mapped_column(Text, default=None)
    package_id: Mapped[uuid.UUID | None] = mapped_column(default=None)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    finished_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # B-40b: when the current PROCESSING claim was taken; older than CLAIM_LEASE → taken over
    claimed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
