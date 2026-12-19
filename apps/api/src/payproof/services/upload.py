"""Document upload: one transaction — idempotency key, version check, duplicate check, stored
file, new document version, package version bump, audit, extraction job."""

import hashlib
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, ErrorCode, NotFound, PackageNotReady, stale_package
from payproof.core.i18n import Msg, tr
from payproof.core.ids import uuid7
from payproof.repositories.models import Document, DocumentVersion, InvoicePackage
from payproof.services import duplicates, files, idempotency
from payproof.services.audit import record
from payproof.services.versioning import bump
from payproof.storage.s3 import Storage
from payproof.worker.queue import PostgresQueue

log = logging.getLogger(__name__)
LABEL = {"invoice": "Faktura", "order": "Sifariş", "delivery": "Təhvil sənədi"}
LABEL_EN = {"invoice": "Invoice", "order": "Order", "delivery": "Delivery note"}
REASON = {  # why the package version went up (approval invalidation text)
    "invoice": Msg("fakturanın yeni versiyası yükləndi", "a new invoice version was uploaded"),
    "order": Msg("sifarişin yeni versiyası yükləndi", "a new order version was uploaded"),
    "delivery": Msg(
        "təhvil sənədinin yeni versiyası yükləndi", "a new delivery note version was uploaded"
    ),
}


@dataclass(frozen=True)
class Upload:
    file_name: str
    data: bytes
    expected_version: int


@dataclass(frozen=True)
class Outcome:
    status_code: int  # 202 accepted, 409 duplicate (both replayed for the same key)
    body: dict[str, Any]


def clean_name(raw: str) -> str:
    """Base name only (browsers may send a path), at most 255 characters."""
    name = PureWindowsPath(PurePosixPath(raw).name).name.strip()
    return name[:255] or "fayl"


async def _locked_package(session: AsyncSession, package_id: uuid.UUID) -> InvoicePackage:
    pkg = await session.scalar(
        select(InvoicePackage)
        .where(InvoicePackage.id == package_id, InvoicePackage.deleted_at.is_(None))
        .with_for_update()  # uploads to one package run one after another
    )
    if pkg is None:
        raise NotFound  # also another company's package
    return pkg


async def _duplicate(
    session: AsyncSession, pkg: InvoicePackage, sha256: str
) -> tuple[DocumentVersion, str] | None:
    """Same bytes anywhere in this package (any document, any version)."""
    row = (
        await session.execute(
            select(DocumentVersion, Document.type)
            .join(Document, Document.id == DocumentVersion.document_id)
            .where(Document.package_id == pkg.id, DocumentVersion.sha256 == sha256)
            .limit(1)
        )
    ).first()
    return (row[0], row[1]) if row else None


async def _reject_duplicate(
    session: AsyncSession,
    actor_id: uuid.UUID,
    pkg: InvoicePackage,
    name: str,
    same: DocumentVersion,
    same_type: str,
) -> Outcome:
    """No new version; the attempt itself is audited (and committed) like any other event."""
    of = f"{LABEL[same_type]} v{same.version_no}"
    await record(
        session,
        actor_id=actor_id,
        action="document.duplicate",
        message=f"Təkrar fayl aşkarlandı: {name} — {of} ilə eyni; yeni versiya yaradılmadı",
        object_type="document_version",
        object_id=same.id,
        package=pkg,
    )
    error = {
        "code": ErrorCode.DUPLICATE_FILE.value,
        "message": tr(
            Msg(
                f"{name}: {of} ilə eyni fayldır — yeni versiya yaradılmadı.",
                f"{name}: the same file as {LABEL_EN[same_type]} v{same.version_no} — "
                "no new version was created.",
            )
        ),
        "details": {
            "document_version_id": str(same.id),
            "version_no": same.version_no,
            # other live packages of the customer that match this one (B-35b)
            "matches": await duplicates.matches_for(session, pkg.id),
        },
    }
    return Outcome(409, {"error": error})


NEW: Literal["new"] = "new"
Target = uuid.UUID | Literal["new"] | None


async def upload(
    session: AsyncSession,
    storage: Storage,
    *,
    actor_id: uuid.UUID,
    package_id: uuid.UUID,
    doc_type: str,
    up: Upload,
    endpoint: str,
    key: uuid.UUID,
    target: Target = None,
) -> Outcome:
    """`target`: the document to version, NEW for another document of `doc_type` (S-37),
    None for the package's first document of that type."""
    info = files.inspect(up.data)  # 413 / 415 before anything is written
    name = clean_name(up.file_name)
    fingerprint = f"{endpoint}|{package_id}|{doc_type}|{up.expected_version}|{info.sha256}|{name}"
    fingerprint += f"|{target}" if target else ""  # unchanged for single-document requests
    replay = await idempotency.claim(
        session,
        endpoint=endpoint,
        key=key,
        request_hash=hashlib.sha256(fingerprint.encode()).hexdigest(),
        actor_id=actor_id,
    )
    if replay:  # before the version check: a retry after success carries the old version
        return Outcome(replay.status_code, replay.body)
    pkg = await _locked_package(session, package_id)
    if pkg.processing:
        raise PackageNotReady(details={"status": "PROCESSING"})
    if up.expected_version != pkg.version:
        raise Conflict(
            stale_package(pkg.version),
            {"current_version": pkg.version, "expected_version": up.expected_version},
        )
    async with _undo_puts(storage) as stored:
        if dup := await _duplicate(session, pkg, info.sha256):
            outcome = await _reject_duplicate(session, actor_id, pkg, name, *dup)
        else:
            doc = await _document(session, pkg, doc_type, target)
            outcome = await _store(session, stored, actor_id, pkg, doc, name, up.data, info)
        await idempotency.complete(
            session, endpoint=endpoint, key=key, status_code=outcome.status_code, body=outcome.body
        )
        await session.commit()
    return outcome


class _Puts:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.keys: list[str] = []

    async def put(self, key: str, data: bytes, mime: str) -> None:
        self.keys.append(key)  # before the call: a put that half-succeeded is deleted too
        await self.storage.put(key, data, mime)


@asynccontextmanager
async def _undo_puts(storage: Storage) -> AsyncIterator[_Puts]:
    """The block failed (or was cancelled) before COMMIT: the rows that would reference its
    objects are rolled back, so the objects go too — no orphan, no row without its file."""
    puts = _Puts(storage)
    try:
        yield puts
    except BaseException:
        for k in puts.keys:
            try:
                await storage.delete(k)
            except Exception as exc:  # never mask the original error
                log.warning("orphan object %s not deleted: %s", k, type(exc).__name__)
        raise


async def _document(
    session: AsyncSession, pkg: InvoicePackage, doc_type: str, target: Target
) -> Document:
    if isinstance(target, uuid.UUID):
        return await session.get_one(Document, target)  # the route resolved it in this tenant
    doc = None
    if target != NEW:
        first = select(Document).where(Document.package_id == pkg.id, Document.type == doc_type)
        doc = await session.scalar(first.order_by(Document.created_at, Document.id).limit(1))
    if doc is None:
        doc = Document(company_id=pkg.company_id, package_id=pkg.id, type=doc_type)
        session.add(doc)
        await session.flush()
    return doc


async def _store(
    session: AsyncSession,
    storage: _Puts,
    actor_id: uuid.UUID,
    pkg: InvoicePackage,
    doc: Document,
    name: str,
    data: bytes,
    info: files.FileInfo,
) -> Outcome:
    doc_type = doc.type
    last = await session.scalar(
        select(func.max(DocumentVersion.version_no)).where(DocumentVersion.document_id == doc.id)
    )
    version_id = uuid7()
    storage_key = f"{pkg.company_id}/{pkg.id}/{version_id}"  # never the client's file name
    # the object is written before COMMIT (never a version without its file); a failed
    # transaction deletes it again (`_undo_puts`)
    await storage.put(storage_key, data, info.mime)
    await bump(session, pkg, REASON[doc_type])
    if doc_type == "delivery":
        pkg.signature_reviewed_by = None  # the review was of the previous note's signature
    version = DocumentVersion(
        id=version_id,
        company_id=pkg.company_id,
        document_id=doc.id,
        version_no=(last or 0) + 1,
        file_name=name,
        storage_key=storage_key,
        sha256=info.sha256,
        mime=info.mime,
        size=len(data),
        pages=info.pages,
        source_kind=info.source_kind,
        uploaded_by=actor_id,
        package_version_at_upload=pkg.version,
    )
    session.add(version)
    await session.flush()
    job = await PostgresQueue().enqueue(
        session,
        company_id=pkg.company_id,
        kind="extract_document",
        payload={"document_version_id": str(version_id), "package_id": str(pkg.id)},
    )
    await record(
        session,
        actor_id=actor_id,
        action="document.uploaded",
        message=f"{LABEL[doc_type]}: {name} (sənəd v{version.version_no}) · paket v{pkg.version}",
        object_type="document_version",
        object_id=version.id,
        package=pkg,
    )
    body = {
        "job_id": str(job.id),
        "package_id": str(pkg.id),
        "document_id": str(doc.id),
        "document_version_id": str(version.id),
    }
    return Outcome(202, body)
