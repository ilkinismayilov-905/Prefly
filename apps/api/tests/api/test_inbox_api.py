"""Inbound mail review queue over HTTP (B-43b, manual review first): operators see mail waiting
for review and retry failed processing; approvers and read-only users get 403; the response
matches the contract."""

import datetime as dt
import uuid
from collections.abc import Callable

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import InboxAlias, InboxMessage
from payproof.repositories.models.system import Job
from payproof.seed.identity import COMPANY_ID
from tests.api.test_contract import assert_matches
from tests.integration.factories import add

Auth = Callable[[str], dict[str, str]]
RECEIVED = dt.datetime(2026, 12, 20, 9, 0, tzinfo=dt.UTC)


async def _message(db: AsyncSession, event: str, status: str) -> uuid.UUID:
    """One active alias per company (partial unique index), shared by every message here."""
    bind_tenant(db, COMPANY_ID)
    alias = await db.scalar(select(InboxAlias).where(InboxAlias.company_id == COMPANY_ID))
    if alias is None:
        alias = InboxAlias(company_id=COMPANY_ID, alias="abcdefghjkmn")
        await add(db, alias)
    m = InboxMessage(
        company_id=COMPANY_ID, alias_id=alias.id, provider="fake", provider_event_id=event,
        message_id=f"<{event}@example.test>", attachments_fingerprint=None,
        received_at=RECEIVED, status=status,
    )  # fmt: skip
    await add(db, m)
    return m.id


async def test_operator_lists_only_messages_waiting_for_review(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    review = await _message(seeded, "api-review", "NEEDS_REVIEW")
    failed = await _message(seeded, "api-failed-q", "FAILED")
    await _message(seeded, "api-done", "PROCESSED")

    r = await client.get("/v1/inbox/review", headers=auth("u1"))

    assert r.status_code == 200, r.text
    assert_matches("InboxReviewList", r.json())
    listed = {i["id"]: i["status"] for i in r.json()["items"]}
    assert listed == {str(review): "NEEDS_REVIEW", str(failed): "FAILED"}


async def test_read_only_user_cannot_read_the_queue(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    r = await client.get("/v1/inbox/review", headers=auth("u5"))
    assert r.status_code == 403


async def test_reprocess_failed_message_is_accepted_and_queued(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    failed = await _message(seeded, "api-failed", "FAILED")

    r = await client.post(f"/v1/inbox/messages/{failed}/reprocess", headers=auth("u1"))

    assert r.status_code == 202, r.text
    assert_matches("InboxReprocessAccepted", r.json())
    assert r.json() == {"id": str(failed), "status": "RECEIVED"}
    bind_tenant(seeded, COMPANY_ID)
    jobs = (await seeded.scalars(select(Job).where(Job.company_id == COMPANY_ID))).all()
    assert any(j.payload.get("inbound_message_id") == str(failed) for j in jobs)
    row = await seeded.get(InboxMessage, failed)
    assert row is not None and row.status == "RECEIVED"


@pytest.mark.parametrize("status", ["NEEDS_REVIEW", "PROCESSED"])
async def test_reprocess_refuses_messages_that_did_not_fail(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth, status: str
) -> None:
    msg = await _message(seeded, f"api-{status}", status)

    r = await client.post(f"/v1/inbox/messages/{msg}/reprocess", headers=auth("u1"))

    assert r.status_code == 409, r.text
