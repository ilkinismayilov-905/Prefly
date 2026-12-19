"""Processing one import item (B-40a), each in its OWN transactions: a short claim (QUEUED →
PROCESSING, visible to the progress counters), then the work, committed on its own — one bad
file never undoes another's package.

The work: a file not recognised as an invoice by deterministic signals → NEEDS_REVIEW (never
passed on automatically); the same file already in a live package of the customer (the existing
duplicate check) → DUPLICATE, no package; otherwise one package through the existing
`create_package` pipeline with a key derived from the item, so running an item again replays
its package and never creates a second. Items of one (customer, file) take turns (advisory
lock), so two copies in one batch cannot both pass the check. An import never approves or
exports. Logs carry ids and codes only, never names or document text."""

import datetime as dt
import logging
import uuid
from collections.abc import Callable

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.classification import DocKind, classify
from payproof.domain.duplicates import Identity
from payproof.domain.import_batch import OPEN, ItemReason, ItemStatus
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ImportBatch, ImportBatchItem
from payproof.services.duplicates import DuplicateInvoice, matches_for_new
from payproof.services.intake_classify import _text
from payproof.services.package_create import NewFile, create_package
from payproof.storage.s3 import Storage

log = logging.getLogger(__name__)
_KEYS = uuid.UUID("0b40a1e5-40a0-4b40-8a40-b40ab40ab40a")  # namespace of derived package keys
Sessions = Callable[[], AsyncSession]


def _end(item: ImportBatchItem, status: ItemStatus, reason: ItemReason | None = None) -> None:
    item.status, item.reason = status.value, reason.value if reason else None
    item.finished_at = dt.datetime.now(dt.UTC)


async def _claim(s: AsyncSession, item_id: uuid.UUID) -> bool:
    """QUEUED, or PROCESSING left by a run that died (the batch job is claimed by one worker
    at a time); a row another transaction holds is skipped."""
    item = await s.scalar(
        select(ImportBatchItem)
        .where(ImportBatchItem.id == item_id, ImportBatchItem.status.in_(list(OPEN)))
        .with_for_update(skip_locked=True)
    )
    if item is None:
        return False
    item.status, item.attempts = ItemStatus.PROCESSING.value, item.attempts + 1
    await s.commit()
    return True


async def _is_duplicate(s: AsyncSession, batch: ImportBatch, sha: str) -> bool:
    await s.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:k))"),
        {"k": f"import:{batch.customer_id}:{sha}"},
    )
    new = Identity(
        customer_id=batch.customer_id, seller_voen=None, buyer_voen=None, number=None,
        issued_on=None, total=None, currency=None, sha256=sha, package_id=None, version_no=None,
    )  # fmt: skip
    return any(m["hard"] for m in await matches_for_new(s, new))


async def _work(s: AsyncSession, storage: Storage, item_id: uuid.UUID) -> None:
    item = await s.get_one(ImportBatchItem, item_id, with_for_update=True)
    if item.status != ItemStatus.PROCESSING:
        return
    batch = await s.get_one(ImportBatch, item.batch_id)
    data = await storage.get(item.storage_key or "")
    if classify(item.file_name, await _text(data)).kind != DocKind.INVOICE:
        return _end(item, ItemStatus.NEEDS_REVIEW, ItemReason.NOT_AN_INVOICE)
    if await _is_duplicate(s, batch, item.sha256):
        return _end(item, ItemStatus.DUPLICATE, ItemReason.DUPLICATE_INVOICE)
    try:
        async with s.begin_nested():  # a refusal undoes only the package's rows
            _, body = await create_package(
                s, storage, actor_id=batch.created_by, customer_id=batch.customer_id,
                owner_id=batch.owner_id, uploads=[NewFile("invoice", item.file_name, data)],
                key=uuid.uuid5(_KEYS, str(item.id)), commit=False,
            )  # fmt: skip
    except DuplicateInvoice:  # the invoice number is already known (demo sets)
        return _end(item, ItemStatus.DUPLICATE, ItemReason.DUPLICATE_INVOICE)
    item.package_id = uuid.UUID(body["package_id"])
    _end(item, ItemStatus.READY)


async def process_item(
    sessions: Sessions, storage: Storage, company_id: uuid.UUID, item_id: uuid.UUID
) -> None:
    """Never raises (but for cancellation): a technical error ends the item FAILED."""
    async with sessions() as s:
        bind_tenant(s, company_id)
        if not await _claim(s, item_id):
            return
    try:
        async with sessions() as s:
            bind_tenant(s, company_id)
            await _work(s, storage, item_id)
            await s.commit()
    except Exception as exc:
        log.warning("import item %s failed: %s", item_id, type(exc).__name__)
        async with sessions() as s:
            bind_tenant(s, company_id)
            item = await s.get_one(ImportBatchItem, item_id, with_for_update=True)
            if item.status == ItemStatus.PROCESSING:
                _end(item, ItemStatus.FAILED, ItemReason.PROCESSING_ERROR)
            await s.commit()
