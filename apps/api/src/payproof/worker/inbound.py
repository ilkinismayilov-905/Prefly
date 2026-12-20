"""`inbound_process` job: load a raw inbound email from storage and run MIME processing."""

import uuid
from collections.abc import Sequence
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import Job
from payproof.repositories.models.inbox import InboxMessage
from payproof.services.mail_process import process_message
from payproof.worker.runner import Handler

INBOUND_PROCESS_JOB = "inbound_process"


class RawStorage(Protocol):
    async def get(self, key: str) -> bytes: ...

    async def put(self, key: str, data: bytes, content_type: str) -> object: ...


def inbound_process_handler(storage: RawStorage) -> Handler:
    async def run(s: AsyncSession, job: Job) -> dict[str, Any]:
        inbound_message_id = uuid.UUID(str(job.payload["inbound_message_id"]))
        msg = await s.scalar(
            select(InboxMessage).where(
                InboxMessage.company_id == job.company_id,
                InboxMessage.id == inbound_message_id,
            )
        )
        if msg is None or msg.raw_key is None:
            raise LookupError("inbox message not found or missing raw_key")
        raw = await storage.get(msg.raw_key)
        status = await process_message(
            s,
            storage,
            company_id=job.company_id,
            inbound_message_id=inbound_message_id,
            raw=raw,
        )
        return {"status": status}

    async def failed(_: AsyncSession, __: Job) -> Sequence[str] | None:
        return None

    return Handler(run=run, failed=failed)
