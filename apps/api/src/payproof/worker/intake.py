"""`purge_upload_sessions` job (B-39a): queued with each upload session to run after it
expires; deletes the stored files of every expired session of the job's company. Idempotent,
so a retry or several queued jobs are harmless."""

from collections.abc import Sequence
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import Job
from payproof.services.intake import purge_expired
from payproof.storage.s3 import Storage
from payproof.worker.runner import Handler


def purge_handler(storage: Storage) -> Handler:
    async def run(s: AsyncSession, _: Job) -> dict[str, Any]:
        return {"purged_files": await purge_expired(s, storage)}  # s is bound to the company

    async def failed(_: AsyncSession, __: Job) -> Sequence[str] | None:
        return None  # nothing half-done: the next job purges what this one left

    return Handler(run=run, failed=failed)
