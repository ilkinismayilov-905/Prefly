"""Upload sessions (B-39a): bound to one company and one member, closed after the TTL; only
CLEAN files are stored, under a temporary key; the cleanup of expired sessions is idempotent."""

import datetime as dt
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import InvalidInput, NotFound
from payproof.domain.intake import MAX_FILES, SESSION_TTL
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    Document,
    Job,
    Membership,
    UploadSession,
    UploadSessionFile,
    User,
)
from payproof.services import intake
from payproof.services.intake import Incoming
from payproof.worker.cli import handlers
from payproof.worker.intake import purge_handler
from tests.integration.factories import Tenant, add, add_fails
from tests.integration.test_upload_service import FakeStorage
from tests.pdf_samples import JS, pdf


def _pdf(js: bool = False) -> bytes:
    return pdf(1, JS if js else None)


async def _each(*files: Incoming) -> AsyncIterator[Incoming]:
    for f in files:
        yield f


async def _add(
    db: AsyncSession, storage: FakeStorage, s: UploadSession, *files: Incoming
) -> list[UploadSessionFile]:
    locked = await intake.owned(db, s.id, s.user_id, lock=True)
    return await intake.add_files(db, storage, locked, _each(*files), len(files))


@pytest.fixture
async def bound(db: AsyncSession, a: Tenant) -> AsyncSession:
    bind_tenant(db, a.company.id)
    return db


async def test_a_session_belongs_to_its_member_and_schedules_its_cleanup(
    bound: AsyncSession, a: Tenant
) -> None:
    before = dt.datetime.now(dt.UTC)
    s = await intake.create(bound, user_id=a.user.id)
    assert (s.company_id, s.user_id) == (a.company.id, a.user.id)
    assert before + SESSION_TTL <= s.expires_at <= dt.datetime.now(dt.UTC) + SESSION_TTL
    job = await bound.scalar(select(Job).where(Job.kind == intake.PURGE_JOB))
    assert job is not None and job.company_id == a.company.id
    assert job.run_after > s.expires_at


async def test_other_members_tenants_and_expired_sessions_are_not_found(
    db: AsyncSession, a: Tenant, b: Tenant
) -> None:
    foreign = UploadSession(
        company_id=b.company.id,
        user_id=b.user.id,
        expires_at=dt.datetime(2999, 1, 1, tzinfo=dt.UTC),
    )
    colleague = User(email="colleague@tenant.test", full_name="Həmkar", title="Operator")
    await add(db, foreign, colleague)
    await add(db, Membership(user_id=colleague.id, company_id=a.company.id, role="operator"))
    bind_tenant(db, a.company.id)
    mine = await intake.create(db, user_id=a.user.id)
    with pytest.raises(NotFound):
        await intake.owned(db, foreign.id, b.user.id)  # another company, even with its owner id
    with pytest.raises(NotFound):
        await intake.owned(db, mine.id, colleague.id)  # same company, another member
    mine.expires_at = dt.datetime.now(dt.UTC) - dt.timedelta(seconds=1)
    with pytest.raises(NotFound) as expired:
        await intake.owned(db, mine.id, a.user.id)
    assert expired.value.details == {"reason": "SESSION_EXPIRED"}


async def test_only_clean_files_are_stored_and_nothing_becomes_a_document(
    bound: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    s = await intake.create(bound, user_id=a.user.id)
    rows = await _add(
        bound,
        storage,
        s,
        Incoming("C:\\Users\\x\\INV-1.pdf", "application/pdf", _pdf()),
        Incoming("js.pdf", "application/pdf", _pdf(js=True)),
        Incoming("arxiv.zip", "application/zip", b"PK\x05\x06" + b"\0" * 18),
    )
    assert [(r.file_name, r.status, r.reason) for r in rows] == [
        ("INV-1.pdf", "CLEAN", None),
        ("js.pdf", "QUARANTINED", "ACTIVE_CONTENT"),
        ("arxiv.zip", "REJECTED", "ARCHIVE_NOT_SUPPORTED"),
    ]
    clean = rows[0]
    assert clean.storage_key == f"intake/{a.company.id}/{s.id}/{clean.id}"
    assert list(storage.objects) == [clean.storage_key]
    assert rows[1].storage_key is None and rows[2].storage_key is None
    assert await bound.scalar(select(Document)) is None
    assert [r.id for r in await intake.files_of(bound, s)] == [r.id for r in rows]


async def test_a_quarantined_file_can_never_carry_a_storage_key(
    bound: AsyncSession, a: Tenant
) -> None:
    s = await intake.create(bound, user_id=a.user.id)
    await add_fails(
        bound,
        UploadSessionFile(
            session_id=s.id, file_name="x.pdf", size_bytes=1, sha256="0" * 64,
            status="QUARANTINED", reason="ENCRYPTED", storage_key="intake/x",
        ),
    )  # fmt: skip


async def test_the_file_limit_and_a_storage_outage(bound: AsyncSession, a: Tenant) -> None:
    s = await intake.create(bound, user_id=a.user.id)
    with pytest.raises(InvalidInput):
        await _add(bound, FakeStorage(), s, *[Incoming("a.pdf", None, b"")] * (MAX_FILES + 1))
    broken = FakeStorage(fail_put=True)
    with pytest.raises(ConnectionError):
        await _add(bound, broken, s, Incoming("a.pdf", None, _pdf()))
    assert broken.deleted == broken.puts  # the half-written object is removed
    assert await intake.files_of(bound, s) == []


async def test_delete_removes_the_row_and_the_object(bound: AsyncSession, a: Tenant) -> None:
    storage = FakeStorage()
    s = await intake.create(bound, user_id=a.user.id)
    (row,) = await _add(bound, storage, s, Incoming("a.pdf", None, _pdf()))
    await intake.delete_file(bound, storage, s, row.id)
    assert storage.objects == {} and await intake.files_of(bound, s) == []
    with pytest.raises(NotFound):
        await intake.delete_file(bound, storage, s, row.id)


async def test_cleanup_purges_expired_sessions_once(bound: AsyncSession, a: Tenant) -> None:
    storage = FakeStorage()
    old, live = [await intake.create(bound, user_id=a.user.id) for _ in range(2)]
    (gone,) = await _add(bound, storage, old, Incoming("a.pdf", None, _pdf()))
    (kept,) = await _add(bound, storage, live, Incoming("b.pdf", None, _pdf()))
    old.expires_at = dt.datetime.now(dt.UTC) - dt.timedelta(minutes=1)
    assert await intake.purge_expired(bound, storage) == 1
    assert list(storage.objects) == [kept.storage_key]
    assert gone.purged_at is not None and old.purged_at is not None and live.purged_at is None
    assert await intake.purge_expired(bound, storage) == 0  # idempotent
    assert storage.deleted == [gone.storage_key]
    job = await bound.scalar(select(Job).where(Job.kind == intake.PURGE_JOB).limit(1))
    assert job is not None
    assert await purge_handler(storage).run(bound, job) == {"purged_files": 0}
    assert intake.PURGE_JOB in handlers()  # the worker runs it
