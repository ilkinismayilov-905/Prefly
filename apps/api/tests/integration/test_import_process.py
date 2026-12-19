"""Processing an import batch through the worker (B-40a). Acceptance: 50 synthetic invoices —
47 succeed (47 packages), 2 duplicates (none created), 1 corrupt (FAILED); running the batch
again, or importing the same files again, creates no package. Nothing is approved or exported."""

import asyncio
import functools

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from payproof.domain.import_batch import progress
from payproof.repositories.models import (
    ApprovalRecord,
    ExportRecord,
    ImportBatch,
    ImportBatchItem,
    InvoicePackage,
)
from payproof.worker.create import create_handler
from payproof.worker.imports import bounded, import_handler
from payproof.worker.queue import PostgresQueue
from payproof.worker.runner import run_once
from tests.integration.factories import Tenant
from tests.integration.test_import_create import create, items, pdf
from tests.integration.test_intake_classify import text_pdf
from tests.integration.test_upload_service import FakeStorage
from tests.services.test_intake_archive import make_zip

JOB = "process_import_batch"


@functools.cache
def fifty() -> bytes:
    """47 distinct invoices, 2 renamed copies of two of them, 1 corrupt file — in one ZIP.
    Built once: a generated PDF differs byte-wise on every call."""
    files = [(f"invoice-{n}.pdf", pdf(n)) for n in range(1, 48)]
    files += [("copy-of-3.pdf", files[2][1]), ("copy-of-30.pdf", files[29][1])]
    files.append(("invoice-99.pdf", b"%PDF-1.4\n broken"))
    return make_zip(*files)


async def run_batch(db: AsyncSession, storage: FakeStorage) -> bool:
    """The worker until the queue is empty: the batch, then the createPackage jobs it queued
    (extraction + the existing duplicate check). Its sessions share the test transaction —
    one connection, so parallelism 1 (`bounded` is tested on its own)."""
    sessions = async_sessionmaker(
        bind=await db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    handlers = {JOB: import_handler(sessions, storage, 1), "create_package": create_handler()}
    ran = False
    while await run_once(sessions, PostgresQueue(), handlers):
        ran = True
    return ran


async def packages(db: AsyncSession, t: Tenant) -> int:
    q = (
        select(func.count())
        .select_from(InvoicePackage)
        .where(InvoicePackage.customer_id == t.customer.id, InvoicePackage.deleted_at.is_(None))
    )
    return await db.scalar(q) or 0


async def counts(db: AsyncSession, batch: ImportBatch) -> tuple[int, int, int, int, int]:
    p = progress(i.status for i in await items(db, batch))
    return p.total, p.ready, p.duplicate, p.failed, p.done


async def test_fifty_invoices_make_47_packages_once(db: AsyncSession, a: Tenant) -> None:
    storage = FakeStorage()
    batch = await create(db, storage, a, ("march.zip", fifty()))
    assert await counts(db, batch) == (50, 0, 0, 1, 1)  # the corrupt file failed its scan
    assert await run_batch(db, storage)
    assert await counts(db, batch) == (50, 47, 2, 1, 50)
    assert await packages(db, a) == 47
    rows = {i.file_name: i for i in await items(db, batch)}
    assert (rows["copy-of-3.pdf"].status, rows["copy-of-3.pdf"].reason) == (
        "DUPLICATE", "DUPLICATE_INVOICE",
    )  # fmt: skip
    assert (rows["invoice-99.pdf"].status, rows["invoice-99.pdf"].reason) == ("FAILED", "CORRUPT")
    assert all(r.package_id for r in rows.values() if r.status == "READY")
    assert {r.attempts for r in rows.values() if r.status != "FAILED"} == {1}

    # the same batch once more (a re-delivered job): every item is done, nothing new
    await PostgresQueue().enqueue(
        db, company_id=a.company.id, kind=JOB, payload={"batch_id": str(batch.id)}
    )
    await db.commit()
    assert await run_batch(db, storage)
    assert await packages(db, a) == 47
    # the same files again in a new batch: duplicates of the live packages
    again = await create(db, storage, a, ("march-again.zip", fifty()))
    assert await run_batch(db, storage)
    assert await counts(db, again) == (50, 0, 49, 1, 50)
    assert await packages(db, a) == 47
    approvals = select(func.count()).select_from(ApprovalRecord)
    exports = select(func.count()).select_from(ExportRecord)
    assert (await db.scalar(approvals), await db.scalar(exports)) == (0, 0)
    pkgs = await db.scalars(
        select(InvoicePackage)
        .where(InvoicePackage.customer_id == a.customer.id)
        .execution_options(populate_existing=True)
    )
    assert {(p.processing, p.deleted_at) for p in pkgs} == {(False, None)}  # extracted, kept


async def test_a_non_invoice_needs_review_and_an_error_fails_only_its_item(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    batch = await create(
        db, storage, a, ("invoice-1.pdf", pdf(1)), ("sifaris-7.pdf", text_pdf("SIFARIS", "PO-7")),
        ("invoice-2.pdf", pdf(2)),
    )  # fmt: skip
    lost = next(i for i in await items(db, batch) if i.file_name == "invoice-2.pdf")
    del storage.objects[lost.storage_key or ""]  # storage lost the object: a technical error
    assert await run_batch(db, storage)
    got = [(i.file_name, i.status, i.reason) for i in await items(db, batch)]
    assert got == [
        ("invoice-1.pdf", "READY", None),
        ("sifaris-7.pdf", "NEEDS_REVIEW", "NOT_AN_INVOICE"),  # never passed on automatically
        ("invoice-2.pdf", "FAILED", "PROCESSING_ERROR"),
    ]
    assert await packages(db, a) == 1
    assert await db.scalar(select(func.count()).select_from(ImportBatchItem)) == 3


async def test_bounded_runs_at_most_limit_at_once() -> None:
    running, peak, seen = 0, 0, []

    async def work(n: int) -> None:
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.01)
        seen.append(n)
        running -= 1

    await bounded(range(12), 3, work)
    assert peak == 3 and sorted(seen) == list(range(12))
