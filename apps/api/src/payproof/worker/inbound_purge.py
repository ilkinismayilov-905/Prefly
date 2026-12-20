"""`purge_inbound_raw` job (B-43b): deletes one inbound message's stored raw .eml after its
retention window. Queued at receive with run_after = RAW_RETENTION; idempotent on retry."""

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import Job
from payproof.services.inbox_retention import RAW_PURGE_JOB, ObjectDeleter, purge_raw
from payproof.worker.runner import Handler

INBOUND_RAW_PURGE_JOB = RAW_PURGE_JOB


def inbound_raw_purge_handler(storage: ObjectDeleter) -> Handler:
    async def run(s: AsyncSession, job: Job) -> dict[str, Any]:
        message_id = uuid.UUID(str(job.payload["inbound_message_id"]))
        purged = await purge_raw(s, storage, company_id=job.company_id, message_id=message_id)
        return {"purged": purged}

    async def failed(_: AsyncSession, __: Job) -> Sequence[str] | None:
        return None  # nothing half-done: the key stays until a retry clears it

    return Handler(run=run, failed=failed)
