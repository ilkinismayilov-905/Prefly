"""Raw inbound mail retention (B-43b): the stored .eml of one message is deleted once its
retention window has passed, and its key is cleared. Attachments are not touched here: a CLEAN
attachment's storage key is constrained by the database, so it needs its own decision.

Idempotent: a message without a raw key is left alone, and a retried job deletes nothing new.
The object goes first, then the row — a failure leaves the key for the next run."""

import uuid
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models.inbox import InboxMessage
from payproof.services import audit

RAW_PURGE_JOB = "purge_inbound_raw"  # queued at receive, runs after RAW_RETENTION


class ObjectDeleter(Protocol):
    async def delete(self, key: str) -> None: ...


async def purge_raw(
    session: AsyncSession, storage: ObjectDeleter, *, company_id: uuid.UUID, message_id: uuid.UUID
) -> bool:
    """True when a stored object was deleted. The session must be bound to `company_id`."""
    msg = await session.scalar(
        select(InboxMessage)
        .where(InboxMessage.company_id == company_id, InboxMessage.id == message_id)
        .with_for_update()
    )
    if msg is None or msg.raw_key is None:
        return False
    await storage.delete(msg.raw_key)
    msg.raw_key = None
    await session.flush()
    await audit.record(
        session,
        actor_id=None,  # system: retention, not a person's action
        action="mail.raw_purged",
        message="Xam poçt saxlama müddətinə görə silindi",
        object_type="inbound_message",
        object_id=message_id,
    )
    return True
