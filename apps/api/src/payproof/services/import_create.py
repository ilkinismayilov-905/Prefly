"""Bulk import (B-40a): a batch from uploaded files (loose files and ZIPs) or from the files of an
upload session, for one customer and one responsible person.

A ZIP is expanded under strict limits (`intake_archive`); an unsafe one becomes a single FAILED
item with its reason, never a partial set. Every file then goes through the ordinary intake
scan: only CLEAN files are stored (under a key without the client's name) and QUEUED; refused
ones are FAILED with the scan reason. The same name + content twice is one item. Quotas per
company: items per batch and open items at once (settings). Processing is the worker's job
(`process_import_batch`); nothing here creates a package."""

import asyncio
import datetime as dt
import hashlib
import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import NOT_A_MEMBER, CustomerArchived, InvalidInput, NotFound
from payproof.core.i18n import Msg
from payproof.core.ids import uuid7
from payproof.core.settings import get_settings
from payproof.domain.import_batch import BATCH_TTL, OPEN, ArchiveLimits, ItemStatus, import_key
from payproof.domain.intake import ScanStatus
from payproof.repositories.models import (
    Customer,
    ImportBatch,
    ImportBatchItem,
    Membership,
    UploadSession,
)
from payproof.services.intake import PURGE_GRACE, Incoming, files_of
from payproof.services.intake_archive import expand, is_archive
from payproof.services.intake_scan import scan
from payproof.services.upload import _undo_puts, clean_name
from payproof.storage.s3 import Storage
from payproof.worker.queue import PostgresQueue

log = logging.getLogger(__name__)
JOB = "process_import_batch"
PURGE_JOB = "purge_import_batches"  # B-40b batch TTL (`services.import_ttl`)
LIMITS = ArchiveLimits()


@dataclass
class _Item:
    row: ImportBatchItem
    data: bytes | None  # stored only when QUEUED


def _too_many(limit: int, reason: str) -> InvalidInput:
    return InvalidInput(
        Msg(f"İdxal limiti aşılır: ən çox {limit} fayl.", f"Import limit exceeded: {limit} files."),
        {"reason": reason, "limit": limit},
    )


async def _batch(
    session: AsyncSession, *, actor_id: uuid.UUID, customer_id: uuid.UUID, owner_id: uuid.UUID,
    upload: UploadSession | None = None,
) -> ImportBatch:  # fmt: skip
    customer = await session.scalar(select(Customer).where(Customer.id == customer_id))
    if customer is None:
        raise NotFound  # also another company's customer
    if customer.archived_at is not None:
        raise CustomerArchived
    owner = await session.scalar(
        select(Membership.id).where(
            Membership.user_id == owner_id, Membership.company_id == customer.company_id,
            Membership.active.is_(True),
        )
    )  # fmt: skip
    if owner is None:
        raise InvalidInput(NOT_A_MEMBER, {"fields": {"owner_id": "?"}})
    batch = ImportBatch(
        id=uuid7(), company_id=customer.company_id, created_by=actor_id, customer_id=customer_id,
        owner_id=owner_id, source="SESSION" if upload else "UPLOAD",
        upload_session_id=upload.id if upload else None,
    )  # fmt: skip
    session.add(batch)
    return batch


def _row(batch: ImportBatch, name: str, sha: str, size: int, **kw: object) -> ImportBatchItem:
    item_id = uuid7()
    return ImportBatchItem(
        id=item_id, company_id=batch.company_id, batch_id=batch.id, position=0, file_name=name,
        import_key=import_key(name, sha), size_bytes=size, sha256=sha, attempts=0, **kw,
    )  # fmt: skip


async def _scanned(
    batch: ImportBatch, name: str, mime: str | None, data: bytes, archive: str | None
) -> _Item:
    verdict = await asyncio.to_thread(scan, name, mime, data)
    info = verdict.info
    sha = info.sha256 if info else _sha(data)
    if verdict.status != ScanStatus.CLEAN or info is None:
        reason = verdict.reason.value if verdict.reason else None
        row = _row(batch, name, sha, len(data), status=ItemStatus.FAILED, reason=reason)
        row.archive_name = archive
        return _Item(row, None)
    row = _row(batch, name, sha, len(data), status=ItemStatus.QUEUED, detected_mime=info.mime)
    row.archive_name, row.storage_key = archive, f"import/{batch.company_id}/{batch.id}/{row.id}"
    return _Item(row, data)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def _expanded(batch: ImportBatch, f: Incoming) -> list[_Item]:
    name = clean_name(f.file_name)
    if not is_archive(name):
        return [await _scanned(batch, name, f.declared_mime, f.data, None)]
    out = await asyncio.to_thread(expand, f.data, LIMITS)
    if out.reason is not None:  # ids and codes only in logs, never names or content
        log.warning("import batch %s: archive refused: %s", batch.id, out.reason)
        row = _row(batch, name, _sha(f.data), len(f.data), status=ItemStatus.FAILED)
        row.reason = out.reason.value
        return [_Item(row, None)]
    return [await _scanned(batch, e.name, None, e.data, name) for e in out.entries]


async def _finish(
    session: AsyncSession, storage: Storage, batch: ImportBatch, items: list[_Item]
) -> ImportBatch:
    unique: dict[str, _Item] = {}
    for it in items:
        unique.setdefault(it.row.import_key, it)  # the same name + content again: one item
    settings = get_settings()
    if len(unique) > settings.import_max_batch_items:
        raise _too_many(settings.import_max_batch_items, "BATCH_TOO_LARGE")
    # one batch creation per company at a time: the open-item quota holds for parallel requests
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"import:{batch.company_id}"}
    )
    open_now = await session.scalar(
        select(func.count()).where(ImportBatchItem.status.in_(list(OPEN)))
    )  # tenant-bound
    queued = sum(1 for it in unique.values() if it.data is not None)
    if (open_now or 0) + queued > settings.import_max_open_items:
        raise _too_many(settings.import_max_open_items, "TENANT_QUOTA")
    await session.flush()  # the batch row first
    async with _undo_puts(storage) as puts:
        for position, it in enumerate(unique.values()):
            it.row.position = position
            if it.data is not None and it.row.storage_key:
                await puts.put(it.row.storage_key, it.data, it.row.detected_mime or "")
            session.add(it.row)
        await session.flush()
        if queued:
            queue = PostgresQueue()
            await queue.enqueue(
                session, company_id=batch.company_id, kind=JOB, payload={"batch_id": str(batch.id)}
            )
            # B-40b: after the TTL the batch's unstarted items are cancelled, its files purged
            purge = await queue.enqueue(
                session, company_id=batch.company_id, kind=PURGE_JOB, payload={}
            )
            purge.run_after = dt.datetime.now(dt.UTC) + BATCH_TTL + PURGE_GRACE
        await session.commit()
    return batch


async def from_files(
    session: AsyncSession, storage: Storage, *, actor_id: uuid.UUID, customer_id: uuid.UUID,
    owner_id: uuid.UUID, files: list[Incoming],
) -> ImportBatch:  # fmt: skip
    batch = await _batch(session, actor_id=actor_id, customer_id=customer_id, owner_id=owner_id)
    items = [it for f in files for it in await _expanded(batch, f)]
    return await _finish(session, storage, batch, items)


async def from_session(
    session: AsyncSession, storage: Storage, *, actor_id: uuid.UUID, upload: UploadSession,
    customer_id: uuid.UUID, owner_id: uuid.UUID,
) -> ImportBatch:  # fmt: skip
    """The session's files, already scanned: CLEAN ones are copied (the session expires and
    its objects are purged), refused ones are reported with their scan reason."""
    batch = await _batch(
        session, actor_id=actor_id, customer_id=customer_id, owner_id=owner_id, upload=upload
    )
    items: list[_Item] = []
    for f in await files_of(session, upload):
        if f.package_id is not None:
            continue  # already confirmed into a package (B-39b)
        if f.status == ScanStatus.CLEAN and f.storage_key and f.purged_at is None:
            data = await storage.get(f.storage_key)
            items.append(await _scanned(batch, f.file_name, f.detected_mime, data, None))
        else:
            row = _row(batch, f.file_name, f.sha256, f.size_bytes, status=ItemStatus.FAILED)
            row.reason = f.reason or "CORRUPT"
            items.append(_Item(row, None))
    if not items:
        raise InvalidInput(details={"fields": {"session_id": "no_files"}})
    return await _finish(session, storage, batch, items)
