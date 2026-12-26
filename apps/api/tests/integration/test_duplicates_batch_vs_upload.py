"""I-46a: the same invoice number reaching PayProof through two doors at once — a direct upload
and an import batch item — leaves exactly one package; the loser is a refusal, not a second row."""

import asyncio
import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ImportBatch, ImportBatchItem, InvoicePackage
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services import import_process, package_create
from payproof.services.package_create import DuplicateInvoice, NewFile, create_package
from tests.integration.test_approval_parallel import committed  # noqa: F401 — fixture
from tests.integration.test_duplicates_service import demo_numbers
from tests.integration.test_upload_service import PDF, FakeStorage


async def _batch_item(engine: AsyncEngine, storage: FakeStorage) -> uuid.UUID:
    data = PDF + b"batch"
    key = "import/race/0"
    await storage.put(key, data, "application/pdf")
    async with AsyncSession(engine, expire_on_commit=False) as s:
        bind_tenant(s, COMPANY_ID)
        batch = ImportBatch(
            id=uuid.uuid4(), created_by=uid("u1"), customer_id=uid("c2"), owner_id=uid("u1"),
            source="UPLOAD",
        )  # fmt: skip
        s.add(batch)
        await s.flush()
        item = ImportBatchItem(
            batch_id=batch.id, position=0, import_key="race", file_name="invoice-batch.pdf",
            size_bytes=len(data), sha256="b" * 64, status="QUEUED", attempts=0, storage_key=key,
        )  # fmt: skip
        s.add(item)
        await s.commit()
        return item.id


async def test_upload_and_batch_item_with_one_number_make_one_package(
    committed: AsyncEngine,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    demo_numbers(monkeypatch, {"invoice-upload.pdf": "INV-9100", "invoice-batch.pdf": "inv 9100"})
    real, seen = package_create._matches, set()

    async def blind_once(s: AsyncSession, pkg: InvoicePackage, sha: str) -> list[dict]:  # type: ignore[type-arg]
        if id(pkg) not in seen:  # both pass the check, as in a real race: the index decides
            seen.add(id(pkg))
            return []
        return await real(s, pkg, sha)

    monkeypatch.setattr(package_create, "_matches", blind_once)
    storage = FakeStorage()
    sessions = async_sessionmaker(committed, expire_on_commit=False)
    item_id = await _batch_item(committed, storage)

    async def upload() -> str:
        async with sessions() as s:
            bind_tenant(s, COMPANY_ID)
            try:
                await create_package(
                    s, storage, actor_id=uid("u1"), customer_id=uid("c2"), owner_id=uid("u1"),
                    uploads=[NewFile("invoice", "invoice-upload.pdf", PDF + b"upload")],
                    key=uuid.uuid4(),
                )  # fmt: skip
            except DuplicateInvoice:
                return "DUPLICATE"
            return "CREATED"

    async def batch() -> str:
        await import_process.process_item(sessions, storage, COMPANY_ID, item_id)
        async with sessions() as s:
            bind_tenant(s, COMPANY_ID)
            return (await s.get_one(ImportBatchItem, item_id)).status

    outcome = tuple(await asyncio.gather(upload(), batch()))
    assert outcome in (("CREATED", "DUPLICATE"), ("DUPLICATE", "READY")), outcome
    async with sessions() as s:
        bind_tenant(s, COMPANY_ID)
        q = select(func.count()).where(
            InvoicePackage.invoice_number_norm == "inv9100", InvoicePackage.deleted_at.is_(None)
        )
        assert await s.scalar(q) == 1
