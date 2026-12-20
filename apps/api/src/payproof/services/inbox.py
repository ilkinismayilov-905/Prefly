"""Inbound email receive use case: verify timestamp and HMAC signature, resolve tenant
solely from an active inbox alias, validate metadata, and persist idempotently."""

from __future__ import annotations

import datetime as dt
import logging
import uuid
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Literal, Protocol

from sqlalchemy import or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.inbox import (
    attachments_fingerprint,
    check_timestamp,
    is_valid_alias,
    verify_signature,
)
from payproof.domain.mail import RAW_RETENTION
from payproof.repositories.base import bind_tenant
from payproof.repositories.models.inbox import InboundAttachment, InboxMessage
from payproof.services.inbox_retention import RAW_PURGE_JOB
from payproof.worker.queue import PostgresQueue

log = logging.getLogger(__name__)
RejectionCode = Literal["BAD_TIMESTAMP", "BAD_SIGNATURE", "UNKNOWN_ALIAS", "INVALID_EVENT"]
ReceiveStatus = Literal["RECEIVED", "DUPLICATE"]


class RawMailStorage(Protocol):
    async def put(self, key: str, data: bytes, content_type: str) -> object: ...


class InboxRejected(Exception):
    def __init__(self, code: RejectionCode) -> None:
        self.code: RejectionCode = code
        super().__init__(code)


@dataclass(frozen=True)
class InboundAttachmentInput:
    sha256: str
    filename: str
    content_type: str
    size_bytes: int


@dataclass(frozen=True)
class InboundEvent:
    provider_event_id: str
    message_id: str
    sender: str | None
    received_at: dt.datetime
    attachments: list[InboundAttachmentInput] = field(default_factory=list)


@dataclass(frozen=True)
class ReceiveResult:
    status: ReceiveStatus
    inbound_message_id: uuid.UUID


def _epoch(value: int | dt.datetime | None) -> int | None:
    if value is None:
        return int(dt.datetime.now(dt.UTC).timestamp())
    if isinstance(value, dt.datetime):
        return int(value.timestamp())
    return None if isinstance(value, bool) or not isinstance(value, int) else value


def _nonempty(value: object, limit: int) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def _validate_event(provider: str, event: InboundEvent) -> str | None:
    if not (
        _nonempty(provider, 32)
        and _nonempty(event.provider_event_id, 128)
        and _nonempty(event.message_id, 512)
        and (event.sender is None or isinstance(event.sender, str))
        and isinstance(event.received_at, dt.datetime)
        and event.received_at.tzinfo is not None
        and isinstance(event.attachments, (list, tuple))
        and all(
            isinstance(a.filename, str)
            and isinstance(a.content_type, str)
            and not isinstance(a.size_bytes, bool)
            and isinstance(a.size_bytes, int)
            and a.size_bytes >= 0
            for a in event.attachments
        )
    ):
        raise InboxRejected("INVALID_EVENT")
    try:
        return attachments_fingerprint([a.sha256 for a in event.attachments])
    except ValueError as exc:
        raise InboxRejected("INVALID_EVENT") from exc


async def _find_duplicate(
    session: AsyncSession,
    company_id: uuid.UUID,
    provider: str,
    event: InboundEvent,
    fingerprint: str | None,
) -> uuid.UUID | None:
    clauses = [
        InboxMessage.provider_event_id == event.provider_event_id,
        InboxMessage.message_id == event.message_id,
    ]
    if fingerprint is not None:
        clauses.append(InboxMessage.attachments_fingerprint == fingerprint)
    q = select(InboxMessage.id).where(
        InboxMessage.company_id == company_id, InboxMessage.provider == provider, or_(*clauses)
    )
    return await session.scalar(q.order_by(InboxMessage.id).limit(1))


async def receive_event(
    session: AsyncSession,
    *,
    provider: str,
    secret: bytes,
    signature_hex: str,
    timestamp: int,
    raw_body: bytes,
    alias: str,
    event: InboundEvent,
    now: int | dt.datetime | None = None,
    raw_mail: bytes | None = None,
    storage: RawMailStorage | None = None,
) -> ReceiveResult:
    """Verify, resolve tenant by active alias, validate, and persist an inbound event."""
    if raw_mail is not None and storage is None:
        raise ValueError("storage is required when raw_mail is provided")
    now_s = _epoch(now)
    ts_ok = not isinstance(timestamp, bool) and isinstance(timestamp, int)
    if now_s is None or not ts_ok or not check_timestamp(now_s, timestamp):
        log.warning("inbox rejected code=BAD_TIMESTAMP")
        raise InboxRejected("BAD_TIMESTAMP")
    if not verify_signature(secret, timestamp, raw_body, signature_hex):
        log.warning("inbox rejected code=BAD_SIGNATURE")
        raise InboxRejected("BAD_SIGNATURE")
    # The alias is the only cross-tenant read: one parameterized lookup, before binding.
    # shortcut: raw SQL because the tenant guard cannot know the company yet; bind right after.
    row = None
    if is_valid_alias(alias):
        row = (
            await session.execute(
                text("SELECT id, company_id FROM inbox_aliases WHERE alias = :a AND active"),
                {"a": alias},
            )
        ).first()
    if row is None:
        log.warning("inbox rejected code=UNKNOWN_ALIAS")
        raise InboxRejected("UNKNOWN_ALIAS")
    alias_row = SimpleNamespace(id=row.id, company_id=row.company_id)
    bind_tenant(session, alias_row.company_id)
    try:
        fp = _validate_event(provider, event)
    except InboxRejected:
        log.warning("inbox rejected company=%s code=INVALID_EVENT", alias_row.company_id)
        raise
    dup = await _find_duplicate(session, alias_row.company_id, provider, event, fp)
    if dup is not None:
        log.info("inbox duplicate company=%s message=%s", alias_row.company_id, dup)
        return ReceiveResult(status="DUPLICATE", inbound_message_id=dup)
    try:
        async with session.begin_nested():
            msg = InboxMessage(
                company_id=alias_row.company_id,
                alias_id=alias_row.id,
                provider=provider,
                provider_event_id=event.provider_event_id,
                message_id=event.message_id,
                attachments_fingerprint=fp,
                received_at=event.received_at,
                status="RECEIVED",
                sender=event.sender[:320] if event.sender is not None else None,
            )
            session.add(msg)
            await session.flush()
            msg_id = msg.id
            for pos, att in enumerate(event.attachments):
                session.add(
                    InboundAttachment(
                        company_id=alias_row.company_id,
                        inbound_message_id=msg_id,
                        position=pos,
                        sha256=att.sha256,
                        filename=att.filename[:255],
                        content_type=att.content_type[:128],
                        size_bytes=att.size_bytes,
                    )
                )
            await session.flush()
            if raw_mail is not None and storage is not None:
                key = f"inbound-raw/{alias_row.company_id}/{msg_id}.eml"
                await storage.put(key, raw_mail, "message/rfc822")
                msg.raw_key = key
                await session.flush()
                purge = await PostgresQueue().enqueue(
                    session,
                    company_id=alias_row.company_id,
                    kind=RAW_PURGE_JOB,
                    payload={"inbound_message_id": str(msg_id)},
                )
                purge.run_after = dt.datetime.now(dt.UTC) + RAW_RETENTION  # B-43b retention
    except IntegrityError:
        dup = await _find_duplicate(session, alias_row.company_id, provider, event, fp)
        if dup is None:
            raise
        log.info("inbox duplicate company=%s message=%s", alias_row.company_id, dup)
        return ReceiveResult(status="DUPLICATE", inbound_message_id=dup)
    log.info("inbox received company=%s message=%s", alias_row.company_id, msg_id)
    return ReceiveResult(status="RECEIVED", inbound_message_id=msg_id)
