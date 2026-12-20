"""Unit tests for inbound provider adapters."""

from __future__ import annotations

import datetime as dt
import json

import pytest

from payproof.services.inbox import InboundAttachmentInput, InboxRejected
from payproof.services.inbox_adapters import FakeInboundAdapter, ParsedInbound, WebhookJsonAdapter

SHA = "a" * 64


def _payload(**overrides: object) -> bytes:
    att = {
        "sha256": SHA,
        "filename": "receipt.pdf",
        "content_type": "application/pdf",
        "size_bytes": 2048,
    }
    body: dict[str, object] = {
        "to": "abcdefghjkmn@inbound.payproof.local",
        "event_id": "evt-001",
        "message_id": "<msg-001@sender.test>",
        "from": "billing@vendor.test",
        "received_at": "2026-03-15T10:30:00+00:00",
        "attachments": [att],
    }
    body.update(overrides)
    return json.dumps(body).encode("utf-8")


def test_webhook_json_valid_payload() -> None:
    adapter = WebhookJsonAdapter()
    assert adapter.name == "webhook-json"
    parsed = adapter.parse(_payload())
    assert isinstance(parsed, ParsedInbound)
    assert parsed.alias == "abcdefghjkmn"
    assert parsed.event.provider_event_id == "evt-001"
    assert parsed.event.message_id == "<msg-001@sender.test>"
    assert parsed.event.sender == "billing@vendor.test"
    assert parsed.event.received_at == dt.datetime(2026, 3, 15, 10, 30, tzinfo=dt.UTC)
    assert parsed.event.attachments == [
        InboundAttachmentInput(SHA, "receipt.pdf", "application/pdf", 2048)
    ]


def test_webhook_json_missing_event_id_raises() -> None:
    raw = json.loads(_payload())
    raw.pop("event_id")
    with pytest.raises(InboxRejected) as exc:
        WebhookJsonAdapter().parse(json.dumps(raw).encode("utf-8"))
    assert exc.value.code == "INVALID_EVENT"


def test_webhook_json_bad_json_raises() -> None:
    with pytest.raises(InboxRejected) as exc:
        WebhookJsonAdapter().parse(b"{not-json")
    assert exc.value.code == "INVALID_EVENT"


def test_webhook_json_naive_received_at_raises() -> None:
    with pytest.raises(InboxRejected) as exc:
        WebhookJsonAdapter().parse(_payload(received_at="2026-03-15T10:30:00"))
    assert exc.value.code == "INVALID_EVENT"


def test_webhook_json_string_size_bytes_raises() -> None:
    bad = {"sha256": SHA, "filename": "r.pdf", "content_type": "application/pdf", "size_bytes": "9"}
    with pytest.raises(InboxRejected) as exc:
        WebhookJsonAdapter().parse(_payload(attachments=[bad]))
    assert exc.value.code == "INVALID_EVENT"


def test_fake_adapter_returns_valid_parsed_inbound() -> None:
    adapter = FakeInboundAdapter()
    assert adapter.name == "fake"
    parsed = adapter.parse(b"dev-evt-42")
    assert isinstance(parsed, ParsedInbound)
    assert parsed.alias == "abcdefghjkmn"
    assert parsed.event.provider_event_id == "dev-evt-42"
    assert parsed.event.received_at.tzinfo is not None
    assert parsed.event.attachments == []
