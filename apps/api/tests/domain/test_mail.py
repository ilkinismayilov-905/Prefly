"""Inbound MIME parsing (B-43b): attachments, body exclusion and hard limits. Pure, no I/O."""

from email.message import EmailMessage, Message
from email.mime.message import MIMEMessage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import pytest

from payproof.domain.mail import (
    MAX_ATTACHMENT_BYTES,
    MAX_ATTACHMENTS,
    MAX_NESTING,
    MAX_RAW_BYTES,
    MailRejected,
    parse_mime,
)


def _mail(
    *attachments: tuple[str, str, bytes], message_id: str | None = "<m1@example.test>"
) -> bytes:
    msg = EmailMessage()
    msg["From"] = "supplier@example.test"
    msg["Subject"] = "Invoice"
    if message_id is not None:
        msg["Message-ID"] = message_id
    msg.set_content("Please find the invoice attached.")
    for filename, mime, data in attachments:
        maintype, subtype = mime.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)
    return msg.as_bytes()


def test_pdf_attachment_is_extracted_and_body_is_not() -> None:
    raw = _mail(("invoice.pdf", "application/pdf", b"%PDF-1.4 test"))

    parsed = parse_mime(raw)

    assert parsed.message_id == "<m1@example.test>"
    assert len(parsed.attachments) == 1
    att = parsed.attachments[0]
    assert att.filename == "invoice.pdf"
    assert att.content_type == "application/pdf"
    assert att.data == b"%PDF-1.4 test"


def test_mail_without_attachments_has_none() -> None:
    parsed = parse_mime(_mail())

    assert parsed.attachments == ()


def test_missing_filename_gets_a_stable_fallback() -> None:
    msg = EmailMessage()
    msg["Message-ID"] = "<m2@example.test>"
    msg.set_content("body")
    msg.add_attachment(b"%PDF-1.4", maintype="application", subtype="pdf")

    parsed = parse_mime(msg.as_bytes())

    assert parsed.attachments[0].filename == "attachment-1"


def test_missing_message_id_is_rejected() -> None:
    with pytest.raises(MailRejected) as exc:
        parse_mime(_mail(message_id=None))

    assert exc.value.code == "NO_MESSAGE_ID"


def test_empty_input_is_rejected() -> None:
    with pytest.raises(MailRejected) as exc:
        parse_mime(b"")

    assert exc.value.code == "NO_MESSAGE_ID"


def test_too_many_attachments_is_rejected() -> None:
    files = [(f"f{i}.pdf", "application/pdf", b"%PDF") for i in range(MAX_ATTACHMENTS + 1)]

    with pytest.raises(MailRejected) as exc:
        parse_mime(_mail(*files))

    assert exc.value.code == "TOO_MANY_ATTACHMENTS"


def test_oversized_attachment_is_rejected() -> None:
    big = b"%" + b"a" * MAX_ATTACHMENT_BYTES

    with pytest.raises(MailRejected) as exc:
        parse_mime(_mail(("big.pdf", "application/pdf", big)))

    assert exc.value.code == "ATTACHMENT_TOO_LARGE"


def test_oversized_mail_is_rejected_before_parsing() -> None:
    with pytest.raises(MailRejected) as exc:
        parse_mime(b"X" * (MAX_RAW_BYTES + 1))

    assert exc.value.code == "MAIL_TOO_LARGE"


def _forwarded(depth: int) -> bytes:
    leaf = EmailMessage()
    leaf["Message-ID"] = "<leaf@example.test>"
    leaf.set_content("x")
    leaf.add_attachment(b"%PDF", maintype="application", subtype="pdf", filename="invoice.pdf")
    msg: Message = leaf
    for i in range(depth):
        outer = MIMEMultipart()
        outer["Message-ID"] = f"<outer{i}@example.test>"
        outer.attach(MIMEText("forwarded"))
        outer.attach(MIMEMessage(msg))
        msg = outer
    return msg.as_bytes()


def test_forwarded_attachment_is_extracted_within_depth() -> None:
    parsed = parse_mime(_forwarded(1))

    assert [a.filename for a in parsed.attachments] == ["invoice.pdf"]


def test_deeply_nested_forwarded_mail_is_rejected() -> None:
    with pytest.raises(MailRejected) as exc:
        parse_mime(_forwarded(MAX_NESTING + 1))

    assert exc.value.code == "TOO_DEEP"
