"""Creating an import batch (B-40a): ZIPs expanded or refused as a whole, every file scanned,
one item per name + content, quotas per company, nothing across tenants."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import InvalidInput, NotFound
from payproof.core.settings import get_settings
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ImportBatch, ImportBatchItem, InvoicePackage, Job
from payproof.services import import_create
from payproof.services.intake import Incoming
from tests.integration.factories import Tenant
from tests.integration.test_intake_classify import text_pdf, upload_files
from tests.integration.test_upload_service import FakeStorage
from tests.services.test_intake_archive import make_zip


def pdf(n: int) -> bytes:
    return text_pdf("HESAB-FAKTURA", f"INV-{n}")


async def create(
    db: AsyncSession, storage: FakeStorage, t: Tenant, *files: tuple[str, bytes]
) -> ImportBatch:
    bind_tenant(db, t.company.id)
    return await import_create.from_files(
        db, storage, actor_id=t.user.id, customer_id=t.customer.id, owner_id=t.user.id,
        files=[Incoming(name, None, data) for name, data in files],
    )  # fmt: skip


async def items(db: AsyncSession, batch: ImportBatch) -> list[ImportBatchItem]:
    q = select(ImportBatchItem).where(ImportBatchItem.batch_id == batch.id)
    q = q.order_by(ImportBatchItem.position).execution_options(populate_existing=True)
    return list(await db.scalars(q))  # fresh: the worker wrote them in its own sessions


async def test_loose_files_and_a_safe_zip_are_scanned_one_by_one(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    archive = make_zip(("in/invoice-2.pdf", pdf(2)), ("run.exe", b"MZ\0\0" + b"\0" * 60))
    batch = await create(db, storage, a, ("invoice-1.pdf", pdf(1)), ("batch.zip", archive))
    got = [(i.file_name, i.archive_name, i.status, i.reason) for i in await items(db, batch)]
    assert got == [
        ("invoice-1.pdf", None, "QUEUED", None),
        ("invoice-2.pdf", "batch.zip", "QUEUED", None),
        ("run.exe", "batch.zip", "FAILED", "EXECUTABLE"),  # quarantined: never stored
    ]
    stored = [i.storage_key for i in await items(db, batch) if i.storage_key]
    assert sorted(storage.objects) == sorted(stored) and len(stored) == 2
    assert all("invoice" not in k for k in stored)  # keys never carry the client's names
    jobs = list(await db.scalars(select(Job).where(Job.company_id == a.company.id)))
    assert sorted((j.kind, j.payload) for j in jobs) == [
        ("process_import_batch", {"batch_id": str(batch.id)}),
        ("purge_import_batches", {}),  # B-40b: the batch TTL
    ]
    assert await db.scalar(select(InvoicePackage.id).limit(1)) is None  # nothing created yet


async def test_an_unsafe_zip_is_one_failed_item_and_nothing_of_it_is_stored(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    archive = make_zip(("invoice-3.pdf", pdf(3)), ("../../etc/invoice-4.pdf", pdf(4)))
    batch = await create(db, storage, a, ("evil.zip", archive))
    [row] = await items(db, batch)
    assert (row.file_name, row.status, row.reason, row.storage_key) == (
        "evil.zip", "FAILED", "PATH_TRAVERSAL", None,
    )  # fmt: skip
    assert storage.objects == {}
    assert await db.scalar(select(Job.id).where(Job.company_id == a.company.id)) is None


async def test_the_same_file_twice_is_one_item_a_renamed_copy_is_another(
    db: AsyncSession, a: Tenant
) -> None:
    same = pdf(5)
    zipped = make_zip(("invoice-5.pdf", same))
    batch = await create(
        db, FakeStorage(), a, ("invoice-5.pdf", same), ("again.zip", zipped), ("copy-5.pdf", same)
    )
    assert [i.file_name for i in await items(db, batch)] == ["invoice-5.pdf", "copy-5.pdf"]


async def test_quotas_per_batch_and_per_company(
    db: AsyncSession, a: Tenant, b: Tenant, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "import_max_batch_items", 2)
    with pytest.raises(InvalidInput) as too_big:
        await create(db, FakeStorage(), a, *((f"invoice-{n}.pdf", pdf(n)) for n in range(3)))
    assert too_big.value.details == {"reason": "BATCH_TOO_LARGE", "limit": 2}
    monkeypatch.setattr(get_settings(), "import_max_open_items", 3)
    await create(db, FakeStorage(), a, ("invoice-6.pdf", pdf(6)), ("invoice-7.pdf", pdf(7)))
    with pytest.raises(InvalidInput) as quota:
        await create(db, FakeStorage(), a, ("invoice-8.pdf", pdf(8)), ("invoice-9.pdf", pdf(9)))
    assert quota.value.details == {"reason": "TENANT_QUOTA", "limit": 3}
    other = AsyncSession(bind=await db.connection(), join_transaction_mode="create_savepoint")
    async with other:  # another company's quota is its own
        await create(other, FakeStorage(), b, ("invoice-8.pdf", pdf(8)), ("invoice-9.pdf", pdf(9)))


async def test_another_companys_customer_or_person_is_refused(
    db: AsyncSession, a: Tenant, b: Tenant
) -> None:
    bind_tenant(db, a.company.id)
    files = [Incoming("invoice-1.pdf", None, pdf(1))]
    with pytest.raises(NotFound):
        await import_create.from_files(
            db, FakeStorage(), actor_id=a.user.id, customer_id=b.customer.id,
            owner_id=a.user.id, files=files,
        )  # fmt: skip
    with pytest.raises(InvalidInput):
        await import_create.from_files(
            db, FakeStorage(), actor_id=a.user.id, customer_id=a.customer.id,
            owner_id=b.user.id, files=files,
        )  # fmt: skip


async def test_a_batch_from_an_upload_session(db: AsyncSession, a: Tenant) -> None:
    storage = FakeStorage()
    s, _ = await upload_files(
        db, storage, a, ("invoice-10.pdf", pdf(10)), ("bad.pdf", b"%PDF-1.4 broken")
    )
    batch = await import_create.from_session(
        db, storage, actor_id=a.user.id, upload=s, customer_id=a.customer.id, owner_id=a.user.id
    )
    assert (batch.source, batch.upload_session_id) == ("SESSION", s.id)
    got = [(i.file_name, i.status, i.reason) for i in await items(db, batch)]
    assert got == [("invoice-10.pdf", "QUEUED", None), ("bad.pdf", "FAILED", "CORRUPT")]
