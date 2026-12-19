import datetime as dt
import uuid
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from payproof.domain.import_batch import ItemStatus, Progress
from payproof.repositories.models import ImportBatch as BatchRow
from payproof.repositories.models import ImportBatchItem as ItemRow


class ImportBatchProgress(BaseModel):
    """Computed from the items at read time."""

    total: int
    queued: int
    processing: int
    ready: int
    duplicate: int
    needs_review: int
    failed: int
    cancelled: int
    done: int

    @classmethod
    def of(cls, p: Progress) -> "ImportBatchProgress":
        return cls(
            total=p.total, queued=p.queued, processing=p.processing, ready=p.ready,
            duplicate=p.duplicate, needs_review=p.needs_review, failed=p.failed,
            cancelled=p.cancelled, done=p.done,
        )  # fmt: skip


class ImportBatchItem(BaseModel):
    """Metadata and outcome only — never the content or a storage link."""

    id: uuid.UUID
    file_name: str
    archive_name: str | None
    size_bytes: int
    sha256: str
    status: ItemStatus
    reason: str | None  # ImportItemReason (openapi): an import or an intake scan reason
    package_id: uuid.UUID | None
    # `attempts` and retry eligibility are in the error report (B-40b), not here

    @classmethod
    def of(cls, r: ItemRow) -> "ImportBatchItem":
        return cls(
            id=r.id, file_name=r.file_name, archive_name=r.archive_name, size_bytes=r.size_bytes,
            sha256=r.sha256, status=ItemStatus(r.status), reason=r.reason, package_id=r.package_id,
        )  # fmt: skip


class ImportBatchSummary(BaseModel):
    id: uuid.UUID
    source: Literal["UPLOAD", "SESSION"]
    customer_id: uuid.UUID
    owner_id: uuid.UUID
    created_by: uuid.UUID
    created_at: dt.datetime
    state: Literal["PROCESSING", "COMPLETED"]
    progress: ImportBatchProgress

    @classmethod
    def of(cls, b: BatchRow, p: Progress) -> "ImportBatchSummary":
        return cls.model_validate({
            "id": b.id, "source": b.source, "customer_id": b.customer_id, "owner_id": b.owner_id,
            "created_by": b.created_by, "created_at": b.created_at, "state": p.state,
            "progress": ImportBatchProgress.of(p),
        })  # fmt: skip


class ImportBatch(BaseModel):
    batch: ImportBatchSummary
    upload_session_id: uuid.UUID | None
    items: list[ImportBatchItem]

    @classmethod
    def full(cls, b: BatchRow, items: list[ItemRow], p: Progress) -> "ImportBatch":
        return cls(
            batch=ImportBatchSummary.of(b, p),
            upload_session_id=b.upload_session_id,
            items=[ImportBatchItem.of(i) for i in items],
        )


class ImportBatchList(BaseModel):
    items: list[ImportBatchSummary]
    next_cursor: str | None


ProblemKind = Literal[
    "ARCHIVE_REFUSED", "FILE_REFUSED", "DUPLICATE", "NOT_AN_INVOICE", "PROCESSING_ERROR",
    "CANCELLED",
]  # fmt: skip


class ImportErrorRow(BaseModel):
    """B-40b: one item that did not become a package — codes and a message, never content."""

    item_id: uuid.UUID
    position: int
    file_name: str
    archive_name: str | None
    status: ItemStatus
    reason: str | None
    kind: ProblemKind
    message: str
    attempts: int
    retriable: bool


class ImportProblemCount(BaseModel):
    kind: ProblemKind
    count: int


class ImportErrorReport(BaseModel):
    batch_id: uuid.UUID
    progress: ImportBatchProgress
    retriable: int
    by_kind: list[ImportProblemCount]
    items: list[ImportErrorRow]

    @classmethod
    def of(cls, body: dict[str, Any]) -> "ImportErrorReport":
        return cls.model_validate({**body, "progress": ImportBatchProgress.of(body["progress"])})


class CreateImportBatchFromSession(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_id: uuid.UUID
    owner_id: uuid.UUID  # the responsible person of every package the batch creates
