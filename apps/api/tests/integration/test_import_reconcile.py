"""B-40b ①: an import item whose package the createPackage job later rejects as a duplicate (the
invoice number becomes known only at extraction) ends DUPLICATE, not READY — deterministically,
in the same transaction that soft-deletes the package; the failure hook again changes nothing."""

import hashlib
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, async_sessionmaker

from payproof.domain.import_batch import progress
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import InvoicePackage, Job
from payproof.services.import_process import process_item
from payproof.worker.create import create_handler
from payproof.worker.extract import no_extraction
from payproof.worker.imports import import_handler
from payproof.worker.queue import PostgresQueue
from payproof.worker.runner import run_once
from tests.integration.factories import Tenant
from tests.integration.test_duplicates_service import _pkg
from tests.integration.test_import_create import create, items, pdf
from tests.integration.test_upload_service import FakeStorage


def _sessions(conn: AsyncConnection) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False
    )


async def test_a_number_duplicate_found_at_extraction_makes_the_item_duplicate(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    batch = await create(db, storage, a, ("invoice-1.pdf", pdf(1)), ("invoice-2.pdf", pdf(2)))
    sessions = _sessions(await db.connection())
    for item in await items(db, batch):  # the batch only: the createPackage jobs wait
        await process_item(sessions, storage, a.company.id, item.id)
    first, second = await items(db, batch)
    assert (first.status, second.status) == ("READY", "READY")  # packages still PROCESSING
    # the number of the first file turns out to be one the customer already has
    existing = await _pkg(db, a, "INV-77", hashlib.sha256(b"other").hexdigest())
    pkg = await db.get_one(InvoicePackage, first.package_id)
    pkg.invoice_number = "inv 77"  # as extraction would read it
    await db.commit()

    handler = create_handler(no_extraction, storage)
    while await run_once(sessions, PostgresQueue(), {"create_package": handler}):
        pass
    first, second = await items(db, batch)
    assert (first.status, first.reason, first.package_id) == (
        "DUPLICATE", "DUPLICATE_INVOICE", None,
    )  # fmt: skip
    assert first.finished_at is not None
    assert (second.status, second.reason) == ("READY", None)  # the other item is untouched
    gone = await db.get_one(InvoicePackage, pkg.id, populate_existing=True)
    assert gone.deleted_at is not None
    assert (await db.get_one(InvoicePackage, existing.id)).deleted_at is None
    p = progress(i.status for i in await items(db, batch))
    assert (p.ready, p.duplicate, p.done) == (1, 1, 2)

    mine = Job.payload["package_id"].astext == str(pkg.id)
    job = await db.scalar(select(Job).where(Job.kind == "create_package", mine))
    assert job is not None and job.error_code == "DUPLICATE_INVOICE"
    async with sessions() as s:  # the failure hook again (re-delivery): nothing changes
        bind_tenant(s, a.company.id)
        await handler.failed(s, await s.get_one(Job, job.id))
        await s.commit()
    again, _ = await items(db, batch)
    assert (again.status, again.finished_at) == ("DUPLICATE", first.finished_at)


async def test_a_package_finished_meanwhile_keeps_its_item_ready(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    batch = await create(db, storage, a, ("invoice-3.pdf", pdf(3)))
    sessions = _sessions(await db.connection())
    handlers = {
        "process_import_batch": import_handler(sessions, storage, 1),
        "create_package": create_handler(no_extraction, storage),
    }
    while await run_once(sessions, PostgresQueue(), handlers):
        pass
    [item] = await items(db, batch)
    assert item.status == "READY" and item.package_id is not None
    job = await db.scalar(select(Job).where(Job.kind == "create_package"))
    assert job is not None
    job.error_code = "DUPLICATE_INVOICE"  # a stray failure hook on a finished package
    await db.commit()
    async with sessions() as s:
        bind_tenant(s, a.company.id)
        await create_handler(no_extraction, storage).failed(s, await s.get_one(Job, job.id))
        await s.commit()
    [item] = await items(db, batch)
    assert (item.status, item.package_id) == ("READY", uuid.UUID(job.payload["package_id"]))
