"""Manual review queue for inbound mail (B-43b, manual-review-first policy)."""

import datetime as dt
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import InboxAlias, InboxMessage
from payproof.services.inbox_review import review_queue
from tests.integration.factories import add, make_tenant

pytestmark = pytest.mark.asyncio
NOW = dt.datetime(2026, 12, 20, 9, 0, tzinfo=dt.UTC)


async def _msg(
    db: AsyncSession, company_id: uuid.UUID, alias_id: uuid.UUID, event_id: str, status: str
) -> None:
    await add(
        db,
        InboxMessage(
            company_id=company_id,
            alias_id=alias_id,
            provider="fake",
            provider_event_id=event_id,
            message_id=f"<{event_id}@example.test>",
            attachments_fingerprint=None,
            received_at=NOW,
            status=status,
        ),
    )


async def test_queue_lists_only_needs_review_of_the_tenant(db: AsyncSession) -> None:
    a = await make_tenant(db)
    b = await make_tenant(db)
    alias_a = InboxAlias(company_id=a.company.id, alias="abcdefghjkmn")
    alias_b = InboxAlias(company_id=b.company.id, alias="pqrstuvwxyz2")
    await add(db, alias_a, alias_b)
    await _msg(db, a.company.id, alias_a.id, "a-review", "NEEDS_REVIEW")
    await _msg(db, a.company.id, alias_a.id, "a-done", "PROCESSED")
    await _msg(db, b.company.id, alias_b.id, "b-review", "NEEDS_REVIEW")

    items = await review_queue(db, company_id=a.company.id)

    assert [i.provider_event_id for i in items] == ["a-review"]


async def test_queue_is_empty_when_nothing_needs_review(db: AsyncSession) -> None:
    t = await make_tenant(db)
    alias = InboxAlias(company_id=t.company.id, alias="abcdefghjkmn")
    await add(db, alias)
    await _msg(db, t.company.id, alias.id, "ok", "PROCESSED")

    assert await review_queue(db, company_id=t.company.id) == []
