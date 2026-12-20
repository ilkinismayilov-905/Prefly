"""Manual review queue for inbound mail (B-43b, manual-review-first policy): messages waiting for
an operator, and a retry for messages whose processing failed. Mail never creates a package here."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, NotFound
from payproof.core.i18n import Msg
from payproof.repositories.base import bind_tenant
from payproof.repositories.models.inbox import InboxMessage
from payproof.services import audit
from payproof.worker.inbound import INBOUND_PROCESS_JOB
from payproof.worker.queue import PostgresQueue

__all__ = ["QUEUE_STATUSES", "NotReprocessable", "reprocess", "review_queue"]

QUEUE_STATUSES = ("NEEDS_REVIEW", "FAILED")


class NotReprocessable(Conflict):
    message = Msg(
        "Yalnız emalı xətayla bitmiş poçt yenidən emal oluna bilər.",
        "Only mail whose processing failed can be reprocessed.",
    )


async def review_queue(
    session: AsyncSession, *, company_id: uuid.UUID, limit: int = 50
) -> list[InboxMessage]:
    """Newest first; the tenant is bound here, so only this company's rows are read."""
    bind_tenant(session, company_id)
    stmt = (
        select(InboxMessage)
        .where(
            InboxMessage.company_id == company_id,
            InboxMessage.status.in_(QUEUE_STATUSES),  # FAILED too: an operator retries it here
        )
        .order_by(InboxMessage.received_at.desc(), InboxMessage.id)
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())


async def reprocess(
    session: AsyncSession, *, company_id: uuid.UUID, actor_id: uuid.UUID, message_id: uuid.UUID
) -> InboxMessage:
    """Only FAILED mail, only in this company (another tenant's id is NotFound). Reuses the
    stored raw mail: the worker reads it back, so nothing is re-received from the provider."""
    bind_tenant(session, company_id)
    msg = await session.scalar(
        select(InboxMessage).where(
            InboxMessage.id == message_id, InboxMessage.company_id == company_id
        )
    )
    if msg is None:
        raise NotFound
    if msg.status != "FAILED":
        raise NotReprocessable
    msg.status = "RECEIVED"
    await session.flush()
    await PostgresQueue().enqueue(
        session,
        company_id=company_id,
        kind=INBOUND_PROCESS_JOB,
        payload={"inbound_message_id": str(msg.id)},
    )
    await audit.record(
        session,
        actor_id=actor_id,
        action="mail.reprocess_requested",
        message="Poçt yenidən emal üçün növbəyə qoyuldu",
        object_type="inbound_message",
        object_id=msg.id,
        detail={},
    )
    await session.commit()  # get_session never commits; status, job and audit land together
    return msg
