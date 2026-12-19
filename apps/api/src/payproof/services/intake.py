"""Smart Upload intake (B-39a): a temporary upload session of one member of one company.
Every file is scanned (`intake_scan`); only CLEAN files are stored, under a temporary key that
never contains the client's file name. Nothing here creates a package document (B-39b).
An expired session is closed; the cleanup job deletes its stored files."""

import asyncio
import datetime as dt
import hashlib
import logging
import uuid
from collections.abc import AsyncIterable
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import InvalidInput, NotFound
from payproof.core.i18n import Msg
from payproof.core.ids import uuid7
from payproof.domain.intake import MAX_FILES, SESSION_TTL, ScanStatus
from payproof.repositories.models import UploadSession, UploadSessionFile
from payproof.services.intake_scan import scan
from payproof.services.upload import _undo_puts, clean_name
from payproof.storage.s3 import Storage
from payproof.worker.queue import PostgresQueue

log = logging.getLogger(__name__)
PURGE_JOB = "purge_upload_sessions"
PURGE_GRACE = dt.timedelta(minutes=5)
EXPIRED = Msg(
    "Yükləmə sessiyasının vaxtı bitib — faylları yenidən yükləyin.",
    "The upload session has expired — upload the files again.",
)


@dataclass(frozen=True)
class Incoming:
    file_name: str  # as sent by the client; sanitized here
    declared_mime: str | None
    data: bytes


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


async def create(session: AsyncSession, *, user_id: uuid.UUID) -> UploadSession:
    """The cleanup job is queued with the session: it runs once the session has expired."""
    upload = UploadSession(user_id=user_id, expires_at=_now() + SESSION_TTL)
    session.add(upload)  # company_id from the bound tenant (tenant guard)
    await session.flush()
    job = await PostgresQueue().enqueue(
        session, company_id=upload.company_id, kind=PURGE_JOB, payload={}
    )
    job.run_after = upload.expires_at + PURGE_GRACE
    await session.flush()
    return upload


async def owned(
    session: AsyncSession, session_id: uuid.UUID, user_id: uuid.UUID, *, lock: bool = False
) -> UploadSession:
    """Another company's or another member's session is 404, like a missing one; the owner
    learns that their own session expired (`details.reason`)."""
    q = select(UploadSession).where(
        UploadSession.id == session_id, UploadSession.user_id == user_id
    )
    upload = await session.scalar(q.with_for_update() if lock else q)
    if upload is None:
        raise NotFound
    if upload.expires_at <= _now():
        raise NotFound(EXPIRED, {"reason": "SESSION_EXPIRED"})
    return upload


async def files_of(session: AsyncSession, upload: UploadSession) -> list[UploadSessionFile]:
    rows = await session.scalars(
        select(UploadSessionFile)
        .where(UploadSessionFile.session_id == upload.id)
        .order_by(UploadSessionFile.created_at, UploadSessionFile.id)
    )
    return list(rows)


async def add_files(
    session: AsyncSession,
    storage: Storage,
    upload: UploadSession,
    incoming: AsyncIterable[Incoming],
    count: int,
) -> list[UploadSessionFile]:
    """`count` files, read one at a time (never all in memory). `upload` must be locked
    (`owned(lock=True)`): the file limit holds for parallel requests. Commits; a failed
    commit deletes the objects it stored."""
    present = await session.scalar(
        select(func.count()).where(UploadSessionFile.session_id == upload.id)
    )
    if (present or 0) + count > MAX_FILES:
        raise InvalidInput(
            Msg(
                f"Bir sessiyada ən çox {MAX_FILES} fayl ola bilər.",
                f"A session holds at most {MAX_FILES} files.",
            ),
            {"max_files": MAX_FILES},
        )
    added: list[UploadSessionFile] = []
    async with _undo_puts(storage) as puts:
        async for f in incoming:
            row = await _scanned(upload, f)
            if row.status == ScanStatus.CLEAN:
                row.storage_key = f"intake/{upload.company_id}/{upload.id}/{row.id}"
                await puts.put(row.storage_key, f.data, row.detected_mime or "")
            session.add(row)
            added.append(row)
        await session.flush()
        await session.commit()
    return added


async def _scanned(upload: UploadSession, f: Incoming) -> UploadSessionFile:
    name = clean_name(f.file_name)
    verdict = await asyncio.to_thread(scan, name, f.declared_mime, f.data)  # CPU: PDF parse
    if verdict.status != ScanStatus.CLEAN:
        # ids and codes only: never the file name or content (security.md)
        log.warning("intake file in session %s %s: %s", upload.id, verdict.status, verdict.reason)
    info = verdict.info
    return UploadSessionFile(
        id=uuid7(),
        company_id=upload.company_id,
        session_id=upload.id,
        file_name=name,
        size_bytes=len(f.data),
        sha256=info.sha256 if info else hashlib.sha256(f.data).hexdigest(),
        declared_mime=(f.declared_mime or "")[:255] or None,
        detected_mime=info.mime if info else None,
        pages=info.pages if info else None,
        status=verdict.status.value,
        reason=verdict.reason.value if verdict.reason else None,
        created_at=_now(),  # upload order: one transaction shares now(), uuid7 is not monotonic
    )


async def delete_file(
    session: AsyncSession, storage: Storage, upload: UploadSession, file_id: uuid.UUID
) -> None:
    row = await session.scalar(
        select(UploadSessionFile).where(
            UploadSessionFile.id == file_id, UploadSessionFile.session_id == upload.id
        )
    )
    if row is None:
        raise NotFound
    key = row.storage_key if row.purged_at is None else None
    await session.delete(row)
    await session.commit()
    if key:  # after the commit: a failed commit never leaves a row without its object
        try:
            await storage.delete(key)
        except Exception as exc:  # the expired-session cleanup does not see it any more
            log.warning("intake object %s not deleted: %s", key, type(exc).__name__)


async def purge_expired(session: AsyncSession, storage: Storage) -> int:
    """Delete the stored files of this company's expired sessions (the session must be bound
    to the company). Idempotent: purged rows are skipped, deleting a gone object is a no-op.
    Objects go first, then the rows are marked — a failure leaves them for the next run."""
    now = _now()
    expired = await session.scalars(
        select(UploadSession)
        .where(UploadSession.expires_at <= now, UploadSession.purged_at.is_(None))
        .order_by(UploadSession.id)
        .with_for_update()  # waits for an add_files that still holds the session
    )
    purged = 0
    for upload in list(expired):
        for row in await files_of(session, upload):
            if row.storage_key and row.purged_at is None:
                await storage.delete(row.storage_key)
                row.purged_at = now
                purged += 1
        upload.purged_at = now
    await session.flush()
    return purged
