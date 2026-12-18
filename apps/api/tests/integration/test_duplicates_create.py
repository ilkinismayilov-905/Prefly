"""B-35b: duplicate matches of a live package — same company and customer only, soft-deleted
ignored, hard (same file / same number) never dismissible."""

import hashlib
import uuid
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    AuditEvent,
    InvoicePackage,
    Job,
)
from payproof.services import package_create
from payproof.services.duplicates import DuplicateInvoice
from payproof.services.package_create import NewFile, create_package
from payproof.worker.create import create_handler
from payproof.worker.extract import no_extraction
from payproof.worker.queue import PostgresQueue
from payproof.worker.runner import run_once
from tests.integration import test_duplicates_service as svc
from tests.integration.factories import Tenant
from tests.integration.test_upload_service import PDF, FakeStorage

t = svc.t  # fixtures shared with the service tests
foreign = svc.foreign
_pkg, demo_numbers = svc._pkg, svc.demo_numbers


async def _create(db: AsyncSession, t: Tenant, name: str, data: bytes, storage: FakeStorage) -> str:
    _, body = await create_package(
        db, storage, actor_id=t.user.id, customer_id=t.customer.id, owner_id=t.user.id,
        uploads=[NewFile("invoice", name, data)], key=uuid.uuid4(),
    )  # fmt: skip
    return str(body["package_id"])


async def test_create_refuses_a_number_written_differently(
    db: AsyncSession, t: Tenant, monkeypatch: pytest.MonkeyPatch
) -> None:
    demo_numbers(monkeypatch, {"a.pdf": "INV-001", "b.pdf": "inv 001"})
    first = await _create(db, t, "a.pdf", PDF + b"1", FakeStorage())
    created = await db.get_one(InvoicePackage, uuid.UUID(first))
    assert (created.invoice_number, created.invoice_number_norm) == ("INV-001", "inv1")
    with pytest.raises(DuplicateInvoice) as err:
        await _create(db, t, "b.pdf", PDF + b"2", FakeStorage())
    [m] = err.value.details["matches"]
    assert m["package_id"] == first and m["hard"] is True
    assert "SAME_NUMBER_FORMAT_ONLY" in m["reasons"]


async def test_unique_index_is_the_backstop_when_the_check_misses(
    db: AsyncSession, t: Tenant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As in a race: the pre-check saw nothing, the insert hits the normalised unique index."""
    demo_numbers(monkeypatch, {"a.pdf": "INV-001", "b.pdf": "inv 001"})
    first = await _create(db, t, "a.pdf", PDF + b"1", FakeStorage())
    real, seen = package_create._matches, set()

    async def blind_once(s: AsyncSession, pkg: InvoicePackage, sha: str) -> list[dict[str, Any]]:
        if id(pkg) not in seen:
            seen.add(id(pkg))
            return []
        return await real(s, pkg, sha)

    monkeypatch.setattr(package_create, "_matches", blind_once)
    storage = FakeStorage()
    with pytest.raises(DuplicateInvoice) as err:
        await _create(db, t, "b.pdf", PDF + b"2", storage)
    assert [m["package_id"] for m in err.value.details["matches"]] == [first]
    assert storage.puts == []  # refused before any file was stored
    live = select(InvoicePackage).where(InvoicePackage.deleted_at.is_(None))
    assert [str(p.id) for p in (await db.scalars(live)).all()] == [first]


async def test_job_fails_on_the_same_file_and_removes_only_its_own_package(
    db: AsyncSession, t: Tenant
) -> None:
    existing = await _pkg(db, t, "INV-1", hashlib.sha256(PDF).hexdigest())
    storage = FakeStorage()
    new_id = uuid.UUID(await _create(db, t, "scan.pdf", PDF, storage))  # number unknown
    handler = create_handler(no_extraction, storage)
    sessions = async_sessionmaker(
        bind=await db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    assert await run_once(sessions, PostgresQueue(), {"create_package": handler})

    job = (await db.scalars(select(Job).execution_options(populate_existing=True))).one()
    assert (job.status, job.error_code, job.attempts) == ("FAILED", "DUPLICATE_INVOICE", 1)
    assert job.result is not None
    [m] = job.result["error_details"]["matches"]
    assert (m["package_id"], m["hard"], m["reasons"]) == (str(existing.id), True, ["SAME_FILE"])
    new = await db.get_one(InvoicePackage, new_id, populate_existing=True)
    old = await db.get_one(InvoicePackage, existing.id, populate_existing=True)
    assert new.deleted_at is not None and new.processing is False
    assert old.deleted_at is None  # the existing package is never touched
    assert storage.deleted == storage.puts and storage.objects == {}
    audits = select(AuditEvent).where(AuditEvent.action == "package.duplicate_rejected")
    assert [e.package_id for e in (await db.scalars(audits)).all()] == [new_id]

    async with sessions() as s:  # the failure hook again (retry, re-delivery): no new event
        bind_tenant(s, t.company.id)
        await handler.failed(s, await s.get_one(Job, job.id))
        await s.commit()
    assert len((await db.scalars(audits)).all()) == 1
