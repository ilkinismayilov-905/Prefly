"""Shared fixtures for inbound mail processing tests (B-43b)."""

import datetime as dt
import hashlib
import uuid
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import InboundAttachment, InboxAlias, InboxMessage
from tests.integration.factories import add, make_tenant
from tests.pdf_samples import pdf

NOW = dt.datetime(2026, 12, 20, 9, 0, tzinfo=dt.UTC)
MID = "<m1@example.test>"
PDF = pdf()
EXE = b"MZ" + b"\x00" * 64


class FakeStorage:
    def __init__(self, fail: bool = False) -> None:
        self.objects: dict[str, bytes] = {}
        self.fail = fail
        self.puts = 0
        self.deletes = 0

    async def delete(self, key: str) -> None:
        self.deletes += 1
        self.objects.pop(key, None)

    async def put(self, key: str, data: bytes, mime: str) -> None:
        if self.fail:
            raise OSError("storage down")
        self.puts += 1
        self.objects[key] = data

    async def get(self, key: str) -> bytes:
        return self.objects[key]


def raw_mail(*files: tuple[str, str, bytes], message_id: str = MID) -> bytes:
    msg = EmailMessage()
    msg["Message-ID"] = message_id
    msg["From"] = "supplier@example.test"
    msg.set_content("Invoice attached.")
    for name, mime, data in files:
        maintype, subtype = mime.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    return msg.as_bytes()


async def seed_message(
    db: AsyncSession, files: list[tuple[str, bytes]], message_id: str = MID
) -> tuple[uuid.UUID, uuid.UUID]:
    t = await make_tenant(db)
    alias = InboxAlias(company_id=t.company.id, alias="abcdefghjkmn")
    await add(db, alias)
    msg = InboxMessage(
        company_id=t.company.id,
        alias_id=alias.id,
        provider="fake",
        provider_event_id=f"evt-{uuid.uuid4()}",
        message_id=message_id,
        attachments_fingerprint=None,
        received_at=NOW,
        status="RECEIVED",
    )
    await add(db, msg)
    for i, (name, data) in enumerate(files):
        mime = "application/pdf" if name.endswith(".pdf") else "application/octet-stream"
        await add(
            db,
            InboundAttachment(
                company_id=t.company.id,
                inbound_message_id=msg.id,
                position=i,
                sha256=hashlib.sha256(data).hexdigest(),
                filename=name,
                content_type=mime,
                size_bytes=len(data),
                scan_status="PENDING_SCAN",
                scan_reason=None,
                storage_key=None,
            ),
        )
    return t.company.id, msg.id


async def attachment_rows(db: AsyncSession, company_id: uuid.UUID) -> list[InboundAttachment]:
    bind_tenant(db, company_id)
    rows = await db.scalars(select(InboundAttachment).order_by(InboundAttachment.position))
    return list(rows)


async def message_status(db: AsyncSession, company_id: uuid.UUID, msg_id: uuid.UUID) -> str:
    bind_tenant(db, company_id)
    return (await db.scalar(select(InboxMessage.status).where(InboxMessage.id == msg_id))) or ""
