"""Manual review queue for inbound mail (B-43b): messages waiting for an operator."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models.inbox import InboxMessage

__all__ = ["review_queue"]


async def review_queue(
    session: AsyncSession, *, company_id: uuid.UUID, limit: int = 50
) -> list[InboxMessage]:
    """Newest first; the tenant is bound here, so only this company's rows are read."""
    bind_tenant(session, company_id)
    stmt = (
        select(InboxMessage)
        .where(InboxMessage.company_id == company_id, InboxMessage.status == "NEEDS_REVIEW")
        .order_by(InboxMessage.received_at.desc(), InboxMessage.id)
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())
