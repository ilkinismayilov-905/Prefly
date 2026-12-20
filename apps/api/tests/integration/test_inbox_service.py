"""Inbound receive use case (B-43a slice 3b): verification, tenant by alias, idempotency."""

import datetime as dt
import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.inbox import sign
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import InboundAttachment, InboxAlias, InboxMessage
from payproof.services.inbox import (
    InboundAttachmentInput,
    InboundEvent,
    InboxRejected,
    ReceiveResult,
    receive_event,
)
from tests.integration.factories import add, make_tenant

pytestmark = pytest.mark.asyncio

SECRET = b"test-secret-not-real"
NOW = 1_800_000_000
BODY = b'{"event":"evt_1"}'
SHA_A = "a" * 64
SHA_B = "b" * 64
RECEIVED_AT = dt.datetime(2026, 12, 20, 9, 0, tzinfo=dt.UTC)


def _event(
    event_id: str = "evt_1",
    message_id: str = "<m1@example.test>",
    sha: list[str] | None = None,
    sender: str | None = None,
) -> InboundEvent:
    hashes = [SHA_A] if sha is None else sha
    atts = [
        InboundAttachmentInput(
            sha256=h, filename=f"f{i}.pdf", content_type="application/pdf", size_bytes=10
        )
        for i, h in enumerate(hashes)
    ]
    return InboundEvent(
        provider_event_id=event_id,
        message_id=message_id,
        sender=sender,
        received_at=RECEIVED_AT,
        attachments=atts,
    )


async def _receive(
    db: AsyncSession,
    alias: str,
    event: InboundEvent,
    *,
    ts: int = NOW,
    signature: str | None = None,
    secret: bytes = SECRET,
) -> ReceiveResult:
    sig = sign(SECRET, ts, BODY) if signature is None else signature
    return await receive_event(
        db,
        provider="fake",
        secret=secret,
        signature_hex=sig,
        timestamp=ts,
        raw_body=BODY,
        alias=alias,
        event=event,
        now=NOW,
    )


async def _alias(
    db: AsyncSession, company_id: uuid.UUID, value: str = "abcdefghjkmn", active: bool = True
) -> None:
    await add(db, InboxAlias(company_id=company_id, alias=value, active=active))


async def _count_messages(db: AsyncSession, company_id: uuid.UUID) -> int:
    bind_tenant(db, company_id)
    return await db.scalar(select(func.count()).select_from(InboxMessage)) or 0


async def test_valid_event_is_received_with_attachments(db: AsyncSession) -> None:
    t = await make_tenant(db)
    await _alias(db, t.company.id)

    result = await _receive(db, "abcdefghjkmn", _event(sha=[SHA_A, SHA_B]))

    assert result.status == "RECEIVED"
    assert await _count_messages(db, t.company.id) == 1
    bind_tenant(db, t.company.id)
    n_att = await db.scalar(select(func.count()).select_from(InboundAttachment))
    assert n_att == 2


async def test_replayed_provider_event_is_duplicate(db: AsyncSession) -> None:
    t = await make_tenant(db)
    await _alias(db, t.company.id)
    first = await _receive(db, "abcdefghjkmn", _event())

    again = await _receive(db, "abcdefghjkmn", _event())

    assert again.status == "DUPLICATE"
    assert again.inbound_message_id == first.inbound_message_id
    assert await _count_messages(db, t.company.id) == 1


async def test_same_message_id_with_new_event_is_duplicate(db: AsyncSession) -> None:
    t = await make_tenant(db)
    await _alias(db, t.company.id)
    await _receive(db, "abcdefghjkmn", _event(event_id="evt_1"))

    again = await _receive(db, "abcdefghjkmn", _event(event_id="evt_2"))

    assert again.status == "DUPLICATE"
    assert await _count_messages(db, t.company.id) == 1


async def test_same_attachments_under_new_message_is_duplicate(db: AsyncSession) -> None:
    t = await make_tenant(db)
    await _alias(db, t.company.id)
    await _receive(db, "abcdefghjkmn", _event(event_id="evt_1", message_id="<m1@x>"))

    again = await _receive(db, "abcdefghjkmn", _event(event_id="evt_2", message_id="<m2@x>"))

    assert again.status == "DUPLICATE"
    assert await _count_messages(db, t.company.id) == 1


async def test_wrong_signature_writes_nothing(db: AsyncSession) -> None:
    t = await make_tenant(db)
    await _alias(db, t.company.id)

    with pytest.raises(InboxRejected) as exc:
        await _receive(db, "abcdefghjkmn", _event(), signature="0" * 64)

    assert exc.value.code == "BAD_SIGNATURE"
    assert await _count_messages(db, t.company.id) == 0


async def test_stale_timestamp_writes_nothing(db: AsyncSession) -> None:
    t = await make_tenant(db)
    await _alias(db, t.company.id)

    with pytest.raises(InboxRejected) as exc:
        await _receive(db, "abcdefghjkmn", _event(), ts=NOW - 301)

    assert exc.value.code == "BAD_TIMESTAMP"
    assert await _count_messages(db, t.company.id) == 0


async def test_unknown_alias_is_rejected(db: AsyncSession) -> None:
    t = await make_tenant(db)

    with pytest.raises(InboxRejected) as exc:
        await _receive(db, "zzzzzzzzzzzz", _event())

    assert exc.value.code == "UNKNOWN_ALIAS"
    assert await _count_messages(db, t.company.id) == 0


async def test_deactivated_alias_is_rejected(db: AsyncSession) -> None:
    t = await make_tenant(db)
    await _alias(db, t.company.id, active=False)

    with pytest.raises(InboxRejected) as exc:
        await _receive(db, "abcdefghjkmn", _event())

    assert exc.value.code == "UNKNOWN_ALIAS"
    assert await _count_messages(db, t.company.id) == 0


async def test_empty_secret_fails_closed(db: AsyncSession) -> None:
    t = await make_tenant(db)
    await _alias(db, t.company.id)

    with pytest.raises(InboxRejected) as exc:
        await _receive(db, "abcdefghjkmn", _event(), secret=b"")

    assert exc.value.code == "BAD_SIGNATURE"
    assert await _count_messages(db, t.company.id) == 0


async def test_sender_naming_another_company_does_not_pick_tenant(db: AsyncSession) -> None:
    t1 = await make_tenant(db)
    t2 = await make_tenant(db)
    await _alias(db, t1.company.id, "abcdefghjkmn")
    await _alias(db, t2.company.id, "pqrstuvwxyz2")

    await _receive(db, "abcdefghjkmn", _event(sender=f"{t2.company.id}@evil.example"))

    msg = await db.scalar(select(InboxMessage))
    assert msg is not None
    assert msg.company_id == t1.company.id
