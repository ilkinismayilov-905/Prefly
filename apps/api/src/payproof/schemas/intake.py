import datetime as dt
import uuid

from pydantic import BaseModel

from payproof.domain.intake import ScanReason, ScanStatus
from payproof.repositories.models import UploadSession as SessionRow
from payproof.repositories.models import UploadSessionFile as FileRow


class UploadSessionFile(BaseModel):
    """Metadata and scan outcome only — never the content or a storage link."""

    id: uuid.UUID
    file_name: str
    size_bytes: int
    sha256: str
    detected_mime: str | None
    pages: int | None
    status: ScanStatus
    reason: ScanReason | None
    created_at: dt.datetime

    @classmethod
    def of(cls, row: FileRow) -> "UploadSessionFile":
        return cls(
            id=row.id,
            file_name=row.file_name,
            size_bytes=row.size_bytes,
            sha256=row.sha256,
            detected_mime=row.detected_mime,
            pages=row.pages,
            status=ScanStatus(row.status),
            reason=ScanReason(row.reason) if row.reason else None,
            created_at=row.created_at,
        )


class UploadSessionFileList(BaseModel):
    items: list[UploadSessionFile]

    @classmethod
    def of(cls, rows: list[FileRow]) -> "UploadSessionFileList":
        return cls(items=[UploadSessionFile.of(r) for r in rows])


class UploadSession(BaseModel):
    id: uuid.UUID
    created_at: dt.datetime
    expires_at: dt.datetime

    @classmethod
    def of(cls, row: SessionRow) -> "UploadSession":
        return cls(id=row.id, created_at=row.created_at, expires_at=row.expires_at)
