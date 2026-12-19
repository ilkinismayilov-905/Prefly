"""`GET /v1/jobs/{id}` — processing state of an upload or package creation."""

import datetime as dt
import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, SerializerFunctionWrapHandler, model_serializer
from sqlalchemy import select

from payproof.api.deps import Member, Session, require
from payproof.core.errors import ErrorCode, FileTooLarge, NotFound, UnsupportedFileType
from payproof.core.i18n import Msg, tr
from payproof.domain.permissions import Permission
from payproof.repositories.models import Job
from payproof.worker.queue import ERROR_DETAILS

router = APIRouter(tags=["documents"])
Viewer = Annotated[Member, Depends(require(Permission.VIEW))]
_MESSAGES: dict[ErrorCode, str | Msg] = {
    ErrorCode.INTERNAL_ERROR: Msg(
        "Sənəd emal oluna bilmədi — faylı yenidən yükləyin.",
        "The document could not be processed — upload the file again.",
    ),
    # permanent failures (worker.runner.PERMANENT): the same text as the upload's refusal
    ErrorCode.UNSUPPORTED_FILE_TYPE: UnsupportedFileType.message,
    ErrorCode.FILE_TOO_LARGE: FileTooLarge.message,
    # B-35b: the half-created package was removed; `details.matches` links the existing one
    ErrorCode.DUPLICATE_INVOICE: Msg(
        "Bu faktura bu müştəri üçün artıq mövcuddur — yeni paket yaradılmadı.",
        "This invoice already exists for this customer — no new package was created.",
    ),
}
_FAILED = Msg("Emal alınmadı.", "Processing failed.")
PUBLIC_KINDS = ("extract_document", "create_package")


class JobError(BaseModel):
    code: ErrorCode
    message: str
    details: dict[str, Any] | None = None  # e.g. DUPLICATE_INVOICE `matches`; omitted if none

    @model_serializer(mode="wrap")
    def _omit_empty(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        out: dict[str, Any] = handler(self)
        if out.get("details") is None:
            out.pop("details", None)  # openapi: an optional object, never null
        return out


class JobOut(BaseModel):
    id: uuid.UUID
    kind: Literal["extract_document", "create_package"]
    status: Literal["QUEUED", "RUNNING", "SUCCEEDED", "FAILED"]
    created_at: dt.datetime
    updated_at: dt.datetime
    result: dict[str, Any] | None
    error: JobError | None


@router.get("/jobs/{job_id}")
async def get_job(job_id: uuid.UUID, session: Session, member: Viewer) -> JobOut:
    # `jobs` is outside the tenant guard (the worker serves all companies): filter here
    job = await session.scalar(
        select(Job).where(
            Job.id == job_id,
            Job.company_id == member.company_id,
            Job.kind.in_(PUBLIC_KINDS),  # internal housekeeping (upload cleanup) is not shown
        )
    )
    if job is None:
        raise NotFound
    code = ErrorCode(job.error_code) if job.error_code else None
    failed = job.status == "FAILED"
    details = (job.result or {}).get(ERROR_DETAILS) if failed else None
    message = tr(_MESSAGES.get(code, _FAILED)) if code else ""
    return JobOut(
        id=job.id,
        kind=job.kind,  # CHECK constraints keep kind and status to the contract's values
        status=job.status,
        created_at=job.created_at,
        updated_at=job.updated_at,
        result=None if failed else job.result,  # a failed job's row keeps only error details
        error=JobError(code=code, message=message, details=details) if code else None,
    )
