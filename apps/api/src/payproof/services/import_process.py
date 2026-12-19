"""Processing one import item (B-40a), each in its OWN transactions: a short claim (QUEUED →
PROCESSING, visible to the progress counters), then the work, committed on its own — one bad
file never undoes another's package.

The work: a file not recognised as an invoice by deterministic signals → NEEDS_REVIEW (never
passed on automatically); the same file already in a live package of the customer (the existing
duplicate check) → DUPLICATE, no package; otherwise one package through the existing
`create_package` pipeline with a key derived from the item, so running an item again replays
its package and never creates a second. Items of one (customer, file) take turns (advisory
lock), so two copies in one batch cannot both pass the check. An import never approves or
exports. Logs carry ids and codes only, never names or document text.

B-40b: a claim carries its time. One older than CLAIM_LEASE (its run died or timed out) is taken
over, at most MAX_ATTEMPTS runs per item; a late run whose claim was taken over writes nothing."""

import datetime as dt
import logging
import uuid
from collections.abc import Callable

from sqlalchemy import ColumnElement, and_, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.classification import DocKind, classify
from payproof.domain.duplicates import Identity
from payproof.domain.import_batch import CLAIM_LEASE, MAX_ATTEMPTS, ItemReason, ItemStatus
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


def claimable(now: dt.datetime) -> ColumnElement[bool]:
    """QUEUED, or a PROCESSING claim older than its lease: the run that took it died or timed
    out (a claim from before B-40b has no time and counts as expired)."""
    item = ImportBatchItem
    stale = or_(item.claimed_at.is_(None), item.claimed_at < now - CLAIM_LEASE)
    processing = and_(item.status == ItemStatus.PROCESSING, stale)
    return or_(item.status == ItemStatus.QUEUED, processing)


async def _claim(s: AsyncSession, item_id: uuid.UUID) -> dt.datetime | None:
    """The claim time, or None: not claimable, or a row another transaction holds (skipped).
    An item that already used every attempt fails instead of running once more."""
    now = dt.datetime.now(dt.UTC)
    item = await s.scalar(
        select(ImportBatchItem)
        .where(ImportBatchItem.id == item_id, claimable(now))
        .with_for_update(skip_locked=True)
    )
    if item is None:
        return None
    if item.attempts >= MAX_ATTEMPTS:  # e.g. a file that kills the worker every time
        _end(item, ItemStatus.FAILED, ItemReason.PROCESSING_ERROR)
        await s.commit()
        return None
    item.status, item.attempts = ItemStatus.PROCESSING.value, item.attempts + 1
    item.claimed_at = now
    await s.commit()
    return now


async def _mine(s: AsyncSession, item_id: uuid.UUID, claim: dt.datetime) -> ImportBatchItem | None:
    """Fence: the item, locked, if it is still PROCESSING under our claim — after a takeover
    the late run writes nothing (the new owner does)."""
    item = await s.get_one(ImportBatchItem, item_id, with_for_update=True, populate_existing=True)
    ours = item.status == ItemStatus.PROCESSING and item.claimed_at == claim
    return item if ours else None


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


async def _work(s: AsyncSession, storage: Storage, item_id: uuid.UUID, claim: dt.datetime) -> None:
    item = await _mine(s, item_id, claim)
    if item is None:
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
        claim = await _claim(s, item_id)
        if claim is None:
            return
    try:
        async with sessions() as s:
            bind_tenant(s, company_id)
            await _work(s, storage, item_id, claim)
            await s.commit()
    except Exception as exc:
        log.warning("import item %s failed: %s", item_id, type(exc).__name__)
        async with sessions() as s:
            bind_tenant(s, company_id)
            if (item := await _mine(s, item_id, claim)) is not None:
                _end(item, ItemStatus.FAILED, ItemReason.PROCESSING_ERROR)
            await s.commit()
