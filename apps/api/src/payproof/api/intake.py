"""Smart Upload intake (B-39a): temporary upload sessions of the calling member. Package
editors only (EDIT_PACKAGE); another member's or company's session answers 404."""

import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, File, Response, UploadFile

from payproof.api.deps import Member, Session, require
from payproof.api.ratelimit import UPLOADS
from payproof.core.errors import InvalidInput
from payproof.core.i18n import Msg
from payproof.domain.intake import MAX_FILES_PER_REQUEST
from payproof.domain.permissions import Permission
from payproof.schemas.intake import UploadSession, UploadSessionFileList
from payproof.services import intake
from payproof.services.files import MAX_BYTES
from payproof.storage.s3 import Storage, get_storage

router = APIRouter(tags=["intake"])
Editor = Annotated[Member, Depends(require(Permission.EDIT_PACKAGE))]
Store = Annotated[Storage, Depends(get_storage)]


@router.post("/upload-sessions", status_code=201)
async def create_upload_session(session: Session, member: Editor) -> UploadSession:
    upload = await intake.create(session, user_id=member.user_id)
    await session.commit()
    return UploadSession.of(upload)


@router.get("/upload-sessions/{session_id}/files")
async def list_upload_session_files(
    session_id: uuid.UUID, session: Session, member: Editor
) -> UploadSessionFileList:
    upload = await intake.owned(session, session_id, member.user_id)
    return UploadSessionFileList.of(await intake.files_of(session, upload))


@router.post(
    "/upload-sessions/{session_id}/files", status_code=201, dependencies=[Depends(UPLOADS)]
)
async def add_upload_session_files(
    session_id: uuid.UUID,
    session: Session,
    member: Editor,
    storage: Store,
    files: Annotated[list[UploadFile], File()],
) -> UploadSessionFileList:
    if not 1 <= len(files) <= MAX_FILES_PER_REQUEST:
        raise InvalidInput(
            Msg(
                f"Bir sorğuda 1–{MAX_FILES_PER_REQUEST} fayl göndərilə bilər.",
                f"Send 1–{MAX_FILES_PER_REQUEST} files per request.",
            ),
            {"max_files": MAX_FILES_PER_REQUEST},
        )
    upload = await intake.owned(session, session_id, member.user_id, lock=True)

    async def incoming() -> AsyncIterator[intake.Incoming]:
        for f in files:  # one byte over the limit is enough to reject it; never more in memory
            yield intake.Incoming(f.filename or "", f.content_type, await f.read(MAX_BYTES + 1))

    added = await intake.add_files(session, storage, upload, incoming(), len(files))
    return UploadSessionFileList.of(added)


@router.delete("/upload-sessions/{session_id}/files/{file_id}", status_code=204)
async def delete_upload_session_file(
    session_id: uuid.UUID, file_id: uuid.UUID, session: Session, member: Editor, storage: Store
) -> Response:
    upload = await intake.owned(session, session_id, member.user_id)
    await intake.delete_file(session, storage, upload, file_id)
    return Response(status_code=204)
