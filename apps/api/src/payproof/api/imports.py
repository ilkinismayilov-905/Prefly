"""Bulk import (B-40a): batches of invoices from loose files, ZIPs or an upload session. Package
editors only (EDIT_PACKAGE); another company's batch, customer or session answers 404. An import
creates packages through the createPackage pipeline; it never approves or exports. B-40b: retry
the technical failures, cancel what has not started, the error report (JSON or CSV)."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile

from payproof.api.deps import Member, Session, require
from payproof.api.ratelimit import UPLOADS
from payproof.core.errors import InvalidInput
from payproof.core.i18n import Msg
from payproof.core.paging import decode_cursor, encode_cursor
from payproof.domain.intake import MAX_FILES_PER_REQUEST
from payproof.domain.permissions import Permission
from payproof.schemas.imports import (
    CreateImportBatchFromSession,
    ImportBatch,
    ImportBatchList,
    ImportErrorReport,
)
from payproof.schemas.imports import ImportBatchSummary as Summary
from payproof.services import import_create, import_reads, import_recovery, import_report, intake
from payproof.services.files import MAX_BYTES
from payproof.services.import_create import LIMITS
from payproof.services.intake_archive import is_archive
from payproof.services.upload import clean_name
from payproof.storage.s3 import Storage, get_storage

router = APIRouter(tags=["intake"])
Editor = Annotated[Member, Depends(require(Permission.EDIT_PACKAGE))]
Store = Annotated[Storage, Depends(get_storage)]


async def _batch(session: Session, batch_id: uuid.UUID) -> ImportBatch:
    return ImportBatch.full(*await import_reads.get(session, batch_id))


@router.post("/import-batches", status_code=201, dependencies=[Depends(UPLOADS)])
async def create_import_batch(
    session: Session, member: Editor, storage: Store,
    customer_id: Annotated[uuid.UUID, Form()], owner_id: Annotated[uuid.UUID, Form()],
    files: Annotated[list[UploadFile], File()],
) -> ImportBatch:  # fmt: skip
    if not 1 <= len(files) <= MAX_FILES_PER_REQUEST:
        raise InvalidInput(
            Msg(
                f"Bir sorğuda 1–{MAX_FILES_PER_REQUEST} fayl göndərilə bilər.",
                f"Send 1–{MAX_FILES_PER_REQUEST} files per request.",
            ),
            {"max_files": MAX_FILES_PER_REQUEST},
        )
    incoming = []
    for f in files:  # one byte over the limit is enough to refuse it; never more in memory
        cap = LIMITS.max_archive_bytes if is_archive(clean_name(f.filename or "")) else MAX_BYTES
        incoming.append(intake.Incoming(f.filename or "", f.content_type, await f.read(cap + 1)))
    batch = await import_create.from_files(
        session, storage, actor_id=member.user_id, customer_id=customer_id, owner_id=owner_id,
        files=incoming,
    )  # fmt: skip
    return await _batch(session, batch.id)


@router.post("/upload-sessions/{session_id}/import-batches", status_code=201)
async def create_import_batch_from_session(
    session_id: uuid.UUID, body: CreateImportBatchFromSession, session: Session,
    member: Editor, storage: Store,
) -> ImportBatch:  # fmt: skip
    upload = await intake.owned(session, session_id, member.user_id, lock=True)
    batch = await import_create.from_session(
        session, storage, actor_id=member.user_id, upload=upload,
        customer_id=body.customer_id, owner_id=body.owner_id,
    )  # fmt: skip
    return await _batch(session, batch.id)


@router.get("/import-batches/{batch_id}")
async def get_import_batch(batch_id: uuid.UUID, session: Session, member: Editor) -> ImportBatch:
    return await _batch(session, batch_id)


@router.post("/import-batches/{batch_id}/retry-failed")
async def retry_failed_import_items(
    batch_id: uuid.UUID, session: Session, member: Editor
) -> ImportBatch:
    await import_recovery.retry_failed(session, batch_id)
    return await _batch(session, batch_id)


@router.post("/import-batches/{batch_id}/cancel-unstarted")
async def cancel_unstarted_import_items(
    batch_id: uuid.UUID, session: Session, member: Editor
) -> ImportBatch:
    await import_recovery.cancel_unstarted(session, batch_id)
    return await _batch(session, batch_id)


@router.get("/import-batches/{batch_id}/error-report", response_model=None)
async def get_import_error_report(
    batch_id: uuid.UUID, session: Session, member: Editor,
    format: Literal["json", "csv"] = "json",
) -> ImportErrorReport | Response:  # fmt: skip
    body = await import_report.report(session, batch_id)
    if format == "json":
        return ImportErrorReport.of(body)
    return Response(
        import_report.as_csv(body),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="import-errors.csv"'},
    )


@router.get("/import-batches")
async def list_import_batches(
    session: Session, member: Editor, cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> ImportBatchList:  # fmt: skip
    rows, next_offset = await import_reads.page(session, decode_cursor(cursor), limit)
    return ImportBatchList(
        items=[Summary.of(b, p) for b, p in rows],
        next_cursor=encode_cursor(next_offset) if next_offset is not None else None,
    )
