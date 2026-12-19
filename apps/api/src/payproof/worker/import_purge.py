"""`purge_import_batches` job (B-40b): queued with each import batch to run after its TTL; cancels
the unstarted items and deletes the import files of every expired batch of the job's company.
Idempotent, so a retry or several queued jobs are harmless."""

from collections.abc import Sequence
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import Job
from payproof.services.import_ttl import purge_expired
from payproof.storage.s3 import Storage
from payproof.worker.runner import Handler


def import_purge_handler(storage: Storage) -> Handler:
    async def run(s: AsyncSession, job: Job) -> dict[str, Any]:
        return {"purged_files": await purge_expired(s, storage, job.company_id)}

    async def failed(_: AsyncSession, __: Job) -> Sequence[str] | None:
        return None  # nothing half-done: the next job purges what this one left

    return Handler(run=run, failed=failed)
