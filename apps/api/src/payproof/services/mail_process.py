"""Inbound email processing use case: parse MIME, verify attachments, scan, and store."""

from __future__ import annotations

import hashlib
import logging
import uuid
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.intake import ScanReason, ScanStatus
from payproof.domain.mail import MailAttachment, MailRejected, parse_mime
from payproof.repositories.base import bind_tenant
from payproof.repositories.models.inbox import InboundAttachment, InboxMessage
from payproof.services import audit
from payproof.services.intake_scan import scan

__all__ = ["AttachmentStorage", "process_message"]
log = logging.getLogger(__name__)
_TERMINAL: frozenset[str] = frozenset({"PROCESSED", "NEEDS_REVIEW", "REJECTED"})

_CLEAN: str = ScanStatus.CLEAN.value
_QUARANTINED: str = ScanStatus.QUARANTINED.value
_CORRUPT: str = ScanReason.CORRUPT.value


class AttachmentStorage(Protocol):
    async def put(self, key: str, data: bytes, content_type: str, /) -> object: ...


class _StorageWriteError(Exception):
    pass


_OUTCOME_TEXT: dict[str, str] = {
    "PROCESSED": "Poçt emalı tamamlandı",
    "NEEDS_REVIEW": "Poçt operator yoxlamasına göndərildi",
    "REJECTED": "Poçt emalı rədd edildi",
    "FAILED": "Poçt emalı uğursuz oldu, təkrar cəhd mümkündür",
}


async def _audit(session: AsyncSession, msg_id: uuid.UUID, outcome: str, code: str) -> None:
    """One append-only event per outcome; the message carries no mail or document text."""
    await audit.record(
        session,
        actor_id=None,  # system: mail processing is not a person's action
        action=f"mail.{outcome.lower()}",
        message=_OUTCOME_TEXT[outcome],
        object_type="inbound_message",
        object_id=msg_id,
        detail={"code": code},
    )


async def _reject(
    session: AsyncSession, msg: InboxMessage, company_id: uuid.UUID, msg_id: uuid.UUID, code: str
) -> str:
    msg.status = "REJECTED"
    await session.flush()
    await _audit(session, msg_id, "REJECTED", code)
    log.warning("mail process rejected company=%s message=%s code=%s", company_id, msg_id, code)
    return "REJECTED"


async def _process_attachments(
    session: AsyncSession,
    storage: AttachmentStorage,
    company_id: uuid.UUID,
    msg_id: uuid.UUID,
    rows: list[InboundAttachment],
    parsed: tuple[MailAttachment, ...],
) -> None:
    counts_differ = len(rows) != len(parsed)
    async with session.begin_nested():
        for row in rows:
            in_range = not counts_differ and 0 <= row.position < len(parsed)
            att = parsed[row.position] if in_range else None
            if att is None or hashlib.sha256(att.data).hexdigest() != row.sha256.lower():
                row.scan_status = _QUARANTINED
                row.scan_reason = _CORRUPT
                row.storage_key = None
                log.info(
                    "mail attachment quarantined company=%s message=%s position=%s code=%s",
                    company_id,
                    msg_id,
                    row.position,
                    _CORRUPT,
                )
                continue

            verdict = scan(att.filename, att.content_type, att.data)
            verdict_status = verdict.status.value
            if verdict_status == _CLEAN:
                key = f"inbound/{company_id}/{msg_id}/{row.position}"
                try:
                    await storage.put(key, att.data, att.content_type)
                except Exception as exc:
                    raise _StorageWriteError from exc
                row.scan_status = _CLEAN
                row.scan_reason = None
                row.storage_key = key
            else:
                row.scan_status = verdict_status
                row.scan_reason = verdict.reason.value if verdict.reason is not None else None
                row.storage_key = None
                log.info(
                    "mail attachment scanned company=%s message=%s position=%s status=%s code=%s",
                    company_id,
                    msg_id,
                    row.position,
                    row.scan_status,
                    row.scan_reason,
                )
        await session.flush()


async def process_message(
    session: AsyncSession,
    storage: AttachmentStorage,
    *,
    company_id: uuid.UUID,
    inbound_message_id: uuid.UUID,
    raw: bytes,
) -> str:
    """Process one inbound message from raw MIME bytes and return its final status."""
    bind_tenant(session, company_id)

    msg = await session.scalar(
        select(InboxMessage).where(
            InboxMessage.company_id == company_id, InboxMessage.id == inbound_message_id
        )
    )
    if msg is None:
        log.warning("mail process missing company=%s message=%s", company_id, inbound_message_id)
        raise LookupError("inbox message not found")
    if msg.status in _TERMINAL:
        log.info(
            "mail process skipped company=%s message=%s status=%s",
            company_id,
            inbound_message_id,
            msg.status,
        )
        return str(msg.status)

    msg.status = "PROCESSING"
    await session.flush()

    try:
        parsed = parse_mime(raw)
    except MailRejected as exc:
        return await _reject(session, msg, company_id, inbound_message_id, exc.code)
    if parsed.message_id != msg.message_id:
        return await _reject(session, msg, company_id, inbound_message_id, "MESSAGE_ID_MISMATCH")

    stmt = (
        select(InboundAttachment)
        .where(
            InboundAttachment.company_id == company_id,
            InboundAttachment.inbound_message_id == inbound_message_id,
        )
        .order_by(InboundAttachment.position)
    )
    rows = list((await session.scalars(stmt)).all())

    if rows:
        try:
            await _process_attachments(
                session, storage, company_id, inbound_message_id, rows, parsed.attachments
            )
        except _StorageWriteError:
            msg.status = "FAILED"
            await session.flush()
            await _audit(session, inbound_message_id, "FAILED", "STORAGE_ERROR")
            log.warning(
                "mail process failed company=%s message=%s code=STORAGE_ERROR",
                company_id,
                inbound_message_id,
            )
            return "FAILED"

    status = "PROCESSED" if rows and all(r.scan_status == _CLEAN for r in rows) else "NEEDS_REVIEW"
    msg.status = status
    await session.flush()
    await _audit(session, inbound_message_id, status, status)
    log.info(
        "mail process done company=%s message=%s status=%s", company_id, inbound_message_id, status
    )
    return status
