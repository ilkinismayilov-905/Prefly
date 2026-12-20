"""Pure stdlib MIME email parser for PayProof ingestion."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from email import policy
from email.message import EmailMessage, Message
from email.parser import BytesParser

RAW_RETENTION: dt.timedelta = dt.timedelta(days=30)  # raw .eml kept this long, then purged (B-43b)
MAX_RAW_BYTES: int = 40 * 1024 * 1024
MAX_ATTACHMENT_BYTES: int = 20 * 1024 * 1024
MAX_ATTACHMENTS: int = 20
MAX_NESTING: int = 3

NO_MESSAGE_ID: str = "NO_MESSAGE_ID"
MAIL_TOO_LARGE: str = "MAIL_TOO_LARGE"
TOO_MANY_ATTACHMENTS: str = "TOO_MANY_ATTACHMENTS"
ATTACHMENT_TOO_LARGE: str = "ATTACHMENT_TOO_LARGE"
TOO_DEEP: str = "TOO_DEEP"

_BODY_CONTENT_TYPES: frozenset[str] = frozenset({"text/plain", "text/html"})


class MailRejected(Exception):
    """Raised when an incoming MIME message fails validation limits."""

    code: str

    def __init__(self, code: str, message: str | None = None) -> None:
        self.code = code
        super().__init__(message or code)


@dataclass(frozen=True)
class MailAttachment:
    """Single extracted MIME attachment."""

    filename: str
    content_type: str
    data: bytes


@dataclass(frozen=True)
class ParsedMail:
    """Validated MIME message metadata and extracted attachments."""

    message_id: str
    sender: str | None
    attachments: tuple[MailAttachment, ...]


def _decode_payload(part: Message) -> bytes:
    if isinstance(part, EmailMessage):
        try:
            content: object = part.get_content()
        except (IndexError, KeyError, LookupError, TypeError, ValueError):
            content = None
        if isinstance(content, bytes):
            return content
    payload = part.get_payload(decode=True)
    if isinstance(payload, bytes):
        return payload
    return b""


def _is_attachment(part: Message, filename: str) -> bool:
    disposition = part.get_content_disposition()
    if disposition == "attachment":
        return True
    return bool(filename) and part.get_content_type() not in _BODY_CONTENT_TYPES


def _collect_part(
    part: Message,
    depth: int,
    attachments: list[MailAttachment],
) -> None:
    content_type = part.get_content_type()
    if content_type == "message/rfc822":
        next_depth = depth + 1
        if next_depth > MAX_NESTING:
            raise MailRejected(TOO_DEEP)
        if part.is_multipart():
            nested_parts = part.get_payload()
            if isinstance(nested_parts, list):
                for nested in nested_parts:
                    if isinstance(nested, Message):
                        _collect_part(nested, next_depth, attachments)
            return
        raw_nested = _decode_payload(part)
        if raw_nested:
            nested_msg = BytesParser(policy=policy.default).parsebytes(raw_nested)
            _collect_part(nested_msg, next_depth, attachments)
        return

    if part.is_multipart():
        subparts = part.get_payload()
        if isinstance(subparts, list):
            for subpart in subparts:
                if isinstance(subpart, Message):
                    _collect_part(subpart, depth, attachments)
        return

    raw_filename = part.get_filename()
    filename = raw_filename.strip() if isinstance(raw_filename, str) else ""
    if not _is_attachment(part, filename):
        return

    if len(attachments) >= MAX_ATTACHMENTS:
        raise MailRejected(TOO_MANY_ATTACHMENTS)

    data = _decode_payload(part)
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise MailRejected(ATTACHMENT_TOO_LARGE)

    resolved_name = filename or f"attachment-{len(attachments) + 1}"
    attachments.append(
        MailAttachment(
            filename=resolved_name,
            content_type=content_type,
            data=data,
        )
    )


def parse_mime(raw: bytes) -> ParsedMail:
    """Parse raw RFC 5322/MIME bytes into validated metadata and attachments."""
    if len(raw) > MAX_RAW_BYTES:
        raise MailRejected(MAIL_TOO_LARGE)

    msg = BytesParser(policy=policy.default).parsebytes(raw)

    raw_message_id = msg.get("Message-ID")
    message_id = str(raw_message_id).strip() if raw_message_id is not None else ""
    if not message_id:
        raise MailRejected(NO_MESSAGE_ID)

    raw_sender = msg.get("From")
    sender = (str(raw_sender).strip() or None) if raw_sender is not None else None

    attachments: list[MailAttachment] = []
    _collect_part(msg, depth=0, attachments=attachments)
    return ParsedMail(
        message_id=message_id,
        sender=sender,
        attachments=tuple(attachments),
    )
