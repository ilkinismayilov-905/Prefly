"""Inbound email provider adapters (pure parsing, no I/O)."""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from typing import Any, Protocol

from payproof.services.inbox import InboundAttachmentInput, InboundEvent, InboxRejected

_FAKE_RECEIVED_AT = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)


@dataclass(frozen=True)
class ParsedInbound:
    alias: str
    event: InboundEvent


class InboundAdapter(Protocol):
    name: str

    def parse(self, raw_body: bytes) -> ParsedInbound: ...


def _require_str(obj: dict[str, Any], key: str, *, allow_empty: bool = False) -> str:
    val = obj.get(key)
    if not isinstance(val, str) or (not allow_empty and not val.strip()):
        raise InboxRejected("INVALID_EVENT")
    return val


def _parse_attachment(item: object) -> InboundAttachmentInput:
    if not isinstance(item, dict):
        raise InboxRejected("INVALID_EVENT")
    sha256 = _require_str(item, "sha256")
    filename = _require_str(item, "filename", allow_empty=True)
    content_type = _require_str(item, "content_type", allow_empty=True)
    size_bytes = item.get("size_bytes")
    if isinstance(size_bytes, bool) or not isinstance(size_bytes, int) or size_bytes < 0:
        raise InboxRejected("INVALID_EVENT")
    return InboundAttachmentInput(
        sha256=sha256, filename=filename, content_type=content_type, size_bytes=size_bytes
    )


def _parse_received_at(raw: object) -> dt.datetime:
    if not isinstance(raw, str):
        raise InboxRejected("INVALID_EVENT")
    try:
        parsed = dt.datetime.fromisoformat(raw)
    except ValueError as exc:
        raise InboxRejected("INVALID_EVENT") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise InboxRejected("INVALID_EVENT")
    return parsed


class WebhookJsonAdapter:
    name: str = "webhook-json"

    def parse(self, raw_body: bytes) -> ParsedInbound:
        if not isinstance(raw_body, bytes):
            raise InboxRejected("INVALID_EVENT")
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise InboxRejected("INVALID_EVENT") from exc
        if not isinstance(payload, dict):
            raise InboxRejected("INVALID_EVENT")
        alias = _require_str(payload, "to").split("@", 1)[0].strip()
        if not alias:
            raise InboxRejected("INVALID_EVENT")
        event_id = _require_str(payload, "event_id")
        message_id = _require_str(payload, "message_id")
        sender = payload.get("from")
        if sender is not None and not isinstance(sender, str):
            raise InboxRejected("INVALID_EVENT")
        received_at = _parse_received_at(payload.get("received_at"))
        raw_atts = payload.get("attachments")
        if not isinstance(raw_atts, list):
            raise InboxRejected("INVALID_EVENT")
        event = InboundEvent(
            provider_event_id=event_id,
            message_id=message_id,
            sender=sender,
            received_at=received_at,
            attachments=[_parse_attachment(item) for item in raw_atts],
        )
        return ParsedInbound(alias=alias, event=event)


class FakeInboundAdapter:
    """Fixed inbound adapter for local development only."""

    name: str = "fake"

    def parse(self, raw_body: bytes) -> ParsedInbound:
        if not isinstance(raw_body, bytes):
            raise InboxRejected("INVALID_EVENT")
        event_id = raw_body.decode("utf-8", errors="replace").strip()[:128] or "fake-event"
        event = InboundEvent(
            provider_event_id=event_id,
            message_id=f"<{event_id}@fake.local>",
            sender="fake@local.invalid",
            received_at=_FAKE_RECEIVED_AT,
            attachments=[],
        )
        return ParsedInbound(alias="abcdefghjkmn", event=event)
