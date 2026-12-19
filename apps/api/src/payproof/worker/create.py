"""`create_package` job: extract every first version (invoice first), end processing, then
link the exact PO and re-validate — the same path as a single upload.

B-35b: an identical file or invoice number in another live package of the customer ends the job
FAILED with DUPLICATE_INVOICE (`Job.error.details.matches`); the failure hook then soft-deletes
the half-created package of THIS job and deletes its stored files — never the existing one.
An import item that created it (B-40b) turns DUPLICATE in the same transaction."""

import datetime as dt
import logging
import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import ErrorCode
from payproof.domain.enums import DocumentStatus
from payproof.domain.import_batch import ItemReason, ItemStatus
from payproof.repositories.models import (
    Document,
    DocumentVersion,
    ImportBatchItem,
    InvoicePackage,
    Job,
)
from payproof.services.audit import record
from payproof.services.duplicates import DuplicateInvoice, hard_conflicts
from payproof.services.linking import after_extraction
from payproof.storage.s3 import Storage
from payproof.worker.extract import Extractor, no_extraction
from payproof.worker.queue import ERROR_DETAILS
from payproof.worker.runner import Handler

log = logging.getLogger(__name__)
_ORDER = {"invoice": 0, "order": 1, "delivery": 2}  # the delivery mock reads the invoice lines


async def _versions(s: AsyncSession, pkg: InvoicePackage) -> list[DocumentVersion]:
    rows = await s.execute(
        select(DocumentVersion, Document.type)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(Document.package_id == pkg.id)
    )
    return [v for v, _ in sorted(rows.all(), key=lambda r: _ORDER[r[1]])]


async def _imported_as_duplicate(s: AsyncSession, pkg: InvoicePackage) -> None:
    """B-40b: the import item that created this package said READY; the number found at
    extraction makes it a duplicate after all. Same transaction as the soft delete, so the item
    never points at a removed package (READY ⇔ package_id: the link goes with the status)."""
    rows = await s.scalars(
        select(ImportBatchItem)
        .where(ImportBatchItem.package_id == pkg.id, ImportBatchItem.status == ItemStatus.READY)
        .with_for_update()
    )
    for item in rows:
        item.status, item.package_id = ItemStatus.DUPLICATE.value, None
        item.reason, item.finished_at = ItemReason.DUPLICATE_INVOICE.value, pkg.deleted_at


async def _reject_duplicate(s: AsyncSession, job: Job, pkg: InvoicePackage) -> list[str]:
    """Soft-delete this job's own half-created package (still PROCESSING); returns the storage
    keys of its files, deleted by the runner only after this is committed (a failed commit must
    never leave a live package without files). Idempotent: an already removed package is left
    alone and its keys are returned again, deleting a gone object is a no-op."""
    versions = await _versions(s, pkg)
    if pkg.deleted_at is None:
        if not pkg.processing:  # finished meanwhile: not a half-created package, keep it
            log.warning("job %s: package %s is not processing; not removed", job.id, pkg.id)
            return []
        for v in versions:
            v.status = DocumentStatus.FAILED
        pkg.processing, pkg.deleted_at = False, dt.datetime.now(dt.UTC)
        await _imported_as_duplicate(s, pkg)
        matches = ((job.result or {}).get(ERROR_DETAILS) or {}).get("matches", [])
        await record(
            s, actor_id=None, action="package.duplicate_rejected",
            message="Bu faktura bu müştəri üçün artıq mövcuddur — dublikat paket silindi",
            package=pkg, detail={"matches": [m["package_id"] for m in matches]},
        )  # fmt: skip
        await s.flush()
    return [v.storage_key for v in versions]


def create_handler(extract: Extractor = no_extraction, storage: Storage | None = None) -> Handler:
    async def run(s: AsyncSession, job: Job) -> dict[str, Any]:
        pkg = await s.get_one(InvoicePackage, uuid.UUID(job.payload["package_id"]))
        for v in await _versions(s, pkg):
            v.status = await extract(s, v)
            await s.flush()
        if matches := await hard_conflicts(s, pkg):  # the runner rolls back, then `failed`
            raise DuplicateInvoice(details={"matches": matches})
        pkg.processing = False
        await record(
            s, actor_id=None, action="document.extracted",
            message="Sahələr və mənbə istinadları çıxarıldı", package=pkg,
        )  # fmt: skip
        await after_extraction(s, pkg)  # exact PO link + first validation run
        return {"package_id": str(pkg.id), "package_version": pkg.version}

    async def failed(s: AsyncSession, job: Job) -> list[str]:
        pkg = await s.get_one(InvoicePackage, uuid.UUID(job.payload["package_id"]))
        if job.error_code == ErrorCode.DUPLICATE_INVOICE:
            return await _reject_duplicate(s, job, pkg)
        for v in await _versions(s, pkg):
            v.status = DocumentStatus.FAILED
        pkg.processing = False  # a person re-uploads; nothing was evaluated
        await record(
            s, actor_id=None, action="document.failed",
            message="Sənədlər emal oluna bilmədi (texniki xəta) — yenidən yükləyin", package=pkg,
        )  # fmt: skip
        return []

    async def purge(keys: Sequence[str]) -> None:
        if storage is not None:
            for key in keys:
                await storage.delete(key)

    return Handler(run, failed, purge)
