"""Smart Upload intake scan (B-39a): a file is CLEAN only when its content is a supported,
intact, unencrypted document without active content; dangerous files are QUARANTINED, other
unsupported files REJECTED — each with a reason code, never silently accepted."""

import io
import zipfile
from typing import Any

import pymupdf
import pytest

from payproof.services.files import MAX_BYTES, XLSX
from payproof.services.intake_scan import ScanReason, ScanStatus, scan
from tests.pdf_samples import pdf, pdf_with_attachment

R = ScanReason
PNG = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + b"\0" * 17 + b"\0\0\0\0IEND\xaeB`\x82"
JPEG = b"\xff\xd8\xff\xe0" + b"\0" * 20 + b"\xff\xd9"
CSV = "kod;miqdar\nPRD-1;5\nŞüşə;2\n".encode()


CFB = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def _pdf(pages: int = 1, **save: Any) -> bytes:
    return pdf(pages, **save)


def _pdf_with(key: str, value: str, **save: Any) -> bytes:
    return pdf(1, {key: value}, **save)


def _zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return buf.getvalue()


def _xlsx(**extra: bytes) -> bytes:
    return _zip({"[Content_Types].xml": b"<Types/>", "xl/workbook.xml": b"<workbook/>", **extra})


@pytest.mark.parametrize(
    ("name", "declared", "data", "mime", "pages"),
    [
        ("INV-1.pdf", "application/pdf", _pdf(2), "application/pdf", 2),
        ("skan.png", "image/png", PNG, "image/png", 1),
        ("skan.JPG", "image/jpeg", JPEG, "image/jpeg", 1),
        ("skan.jpeg", "", JPEG, "image/jpeg", 1),
        ("cədvəl.csv", "application/vnd.ms-excel", CSV, "text/csv", None),
        ("cədvəl.xlsx", "application/octet-stream", _xlsx(), XLSX, None),
        ("sahibli.pdf", None, _pdf(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="o"), None, 1),
    ],
)
def test_supported_intact_files_are_clean(
    name: str, declared: str | None, data: bytes, mime: str | None, pages: int | None
) -> None:
    v = scan(name, declared, data)
    assert (v.status, v.reason) == (ScanStatus.CLEAN, None)
    assert v.info is not None and v.info.pages == pages
    assert v.info.mime == (mime or "application/pdf")


@pytest.mark.parametrize(
    ("name", "data", "reason"),
    [
        ("şifrəli.pdf", _pdf(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="u"), R.ENCRYPTED),
        ("js.pdf", _pdf_with("OpenAction", "<</S/JavaScript/JS(app.alert(1))>>"), R.ACTIVE_CONTENT),
        ("hex.pdf", _pdf_with("OpenAction", "<</S/J#61vaScript/JS(x)>>"), R.ACTIVE_CONTENT),
        ("run.pdf", _pdf_with("OpenAction", "<</S/Launch/F(cmd.exe)>>"), R.ACTIVE_CONTENT),
        (
            "objstm.pdf",  # hidden in a compressed object stream
            _pdf_with("OpenAction", "<</S/JavaScript/JS(x)>>", use_objstms=1, garbage=1),
            R.ACTIVE_CONTENT,
        ),
        ("forma.pdf", _pdf_with("AcroForm", "<</XFA(x)/Fields[]>>"), R.ACTIVE_CONTENT),
        ("yarımçıq.pdf", b"%PDF-1.7\n\x00\x01garbage", R.CORRUPT),
        ("makro.xlsx", _xlsx(**{"xl/vbaProject.bin": b"\0"}), R.ACTIVE_CONTENT),
        ("activex.xlsx", _xlsx(**{"xl/activeX/activeX1.xml": b"<x/>"}), R.ACTIVE_CONTENT),
        ("obyekt.xlsx", _xlsx(**{"xl/embeddings/oleObject1.bin": b"\0"}), R.EMBEDDED_FILE),
        ("bomba.xlsx", _xlsx(**{"xl/big.xml": b"\0" * (201 * 1024 * 1024)}), R.COMPRESSION_BOMB),
        ("kəsik.xlsx", _xlsx()[:-30], R.CORRUPT),
        ("kəsik.png", PNG[:-12], R.CORRUPT),
        ("əlavəli.png", PNG + b"<script>", R.CORRUPT),
        ("kəsik.jpg", JPEG[:-2], R.CORRUPT),
        ("faktura.pdf", b"MZ\x90\x00" + b"\0" * 60, R.EXECUTABLE),
        ("x.csv", b"\x7fELF\x02\x01\x01" + b"\0" * 40, R.EXECUTABLE),
        ("şifrəli.xlsx", CFB + "EncryptedPackage".encode("utf-16-le"), R.ENCRYPTED),
        ("köhnə.xls", CFB + b"\0" * 64, R.ACTIVE_CONTENT),
        ("səhifə.csv", b"a,b\n<script>alert(1)</script>\n", R.ACTIVE_CONTENT),
        ("skript.csv", b"#!/bin/sh;x\nrm -rf /\n", R.ACTIVE_CONTENT),
    ],
)  # fmt: skip
def test_dangerous_files_are_quarantined(name: str, data: bytes, reason: ScanReason) -> None:
    v = scan(name, None, data)
    assert (v.status, v.reason) == (ScanStatus.QUARANTINED, reason)


def test_embedded_pdf_file_is_quarantined() -> None:
    v = scan("əlavə.pdf", None, pdf_with_attachment())
    assert (v.status, v.reason) == (ScanStatus.QUARANTINED, R.EMBEDDED_FILE)


@pytest.mark.parametrize(
    ("name", "declared", "data", "reason"),
    [
        ("boş.pdf", None, b"", R.EMPTY_FILE),
        ("böyük.pdf", None, b"%PDF-" + b"\0" * MAX_BYTES, R.FILE_TOO_LARGE),
        ("uzun.pdf", None, _pdf(51), R.TOO_MANY_PAGES),
        ("arxiv.zip", "application/zip", _zip({"a.pdf": _pdf()}), R.ARCHIVE_NOT_SUPPORTED),
        ("arxiv.pdf", None, b"\x1f\x8b\x08" + b"\0" * 20, R.ARCHIVE_NOT_SUPPORTED),
        ("söz.docx", None, _zip({"[Content_Types].xml": b"<T/>", "word/document.xml": b"<d/>"}),
         R.ARCHIVE_NOT_SUPPORTED),
        ("naməlum.bin", None, b"\x00\x01binary\xff\xfe", R.UNSUPPORTED_TYPE),
        ("faktura.png", "image/png", _pdf(), R.EXTENSION_MISMATCH),
        ("faktura", None, _pdf(), R.EXTENSION_MISMATCH),
        ("faktura.pdf", "image/png", _pdf(), R.MIME_MISMATCH),
    ],
)  # fmt: skip
def test_unsupported_files_are_rejected_with_a_reason(
    name: str, declared: str | None, data: bytes, reason: ScanReason
) -> None:
    v = scan(name, declared, data)
    assert (v.status, v.reason, v.info) == (ScanStatus.REJECTED, reason, None)


def test_danger_wins_over_a_wrong_name() -> None:
    js = _pdf_with("OpenAction", "<</S/JavaScript/JS(x)>>")
    assert scan("şəkil.png", "image/png", js).status is ScanStatus.QUARANTINED
