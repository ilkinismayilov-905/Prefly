"""Smart Upload intake scan (B-39a, states in `domain.intake`). Type, size and page limits come
from `files.inspect` (security.md); on top of it a temporary intake refuses corrupt, encrypted
and active content. Nothing in the file is executed or rendered; PDFs are parsed, archives are
only listed. shortcut: a static check, not an antivirus engine — an AV scanner would plug in
as an asynchronous step (PENDING_SCAN)."""

import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath

import pymupdf

from payproof.core.errors import FileTooLarge, UnsupportedFileType
from payproof.domain.intake import ScanReason, ScanStatus, status_for
from payproof.services import files

__all__ = ["ScanReason", "ScanStatus", "Verdict", "scan"]


@dataclass(frozen=True)
class Verdict:
    status: ScanStatus
    reason: ScanReason | None
    info: files.FileInfo | None  # only for CLEAN


EXTENSIONS = {
    "application/pdf": {".pdf"},
    "image/png": {".png"},
    "image/jpeg": {".jpg", ".jpeg"},
    "text/csv": {".csv"},
    files.XLSX: {".xlsx"},
}
# what browsers send for these types; empty or octet-stream says nothing and is allowed
_DECLARED = {
    "application/pdf": {"application/pdf", "application/x-pdf"},
    "image/png": {"image/png"},
    "image/jpeg": {"image/jpeg", "image/pjpeg"},
    "text/csv": {"text/csv", "application/csv", "text/plain", "application/vnd.ms-excel"},
    files.XLSX: {files.XLSX},
}
_GENERIC = {"", "application/octet-stream", "binary/octet-stream"}

MAX_UNPACKED = 200 * 1024 * 1024  # an XLSX that inflates beyond this is a zip bomb
MAX_ENTRIES = 10_000
_ELF, _MACHO = b"\x7fELF", (b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe")
_EXECUTABLE = (_ELF, b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", *_MACHO)
_CFB = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # OLE: encrypted OOXML or legacy Office (macros)
_ENCRYPTED_PACKAGE = "EncryptedPackage".encode("utf-16-le")
_ARCHIVES = (b"PK\x03\x04", b"PK\x05\x06", b"\x1f\x8b", b"7z\xbc\xaf\x27\x1c", b"Rar!")
_MARKUP = re.compile(rb"<\s*(script|html|svg|iframe|object|embed)\b|<\?php", re.IGNORECASE)
# PDF names are decoded by the parser (`/J#61vaScript` reads as `/JavaScript`)
_PDF_ACTIVE = re.compile(r"/(JavaScript|JS|Launch|RichMedia|XFA|SubmitForm|ImportData)\b")
_PDF_EMBEDDED = re.compile(r"/(EmbeddedFiles?|FileAttachment)\b")


def _verdict(reason: ScanReason) -> Verdict:
    return Verdict(status_for(reason), reason, None)


def _by_magic(data: bytes) -> ScanReason | None:
    if data.startswith(_EXECUTABLE) or (data.startswith(b"MZ") and b"\0" in data[:64]):
        return ScanReason.EXECUTABLE
    if data.startswith(_CFB):
        return ScanReason.ENCRYPTED if _ENCRYPTED_PACKAGE in data else ScanReason.ACTIVE_CONTENT
    return None


def _unsupported(data: bytes) -> ScanReason:
    if data.startswith(b"PK\x03\x04"):
        try:
            zipfile.ZipFile(io.BytesIO(data)).close()
        except zipfile.BadZipFile:
            return ScanReason.CORRUPT  # a broken workbook or archive
    if data.startswith(_ARCHIVES):
        return ScanReason.ARCHIVE_NOT_SUPPORTED
    return ScanReason.UNSUPPORTED_TYPE


def _pdf(data: bytes) -> ScanReason | None:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")  # type: ignore[no-untyped-call]
    except Exception:  # MuPDF cannot even repair it
        return ScanReason.CORRUPT
    with doc:
        if doc.needs_pass:  # an owner password alone only restricts printing etc.
            return ScanReason.ENCRYPTED
        if doc.page_count < 1:
            return ScanReason.CORRUPT
        if doc.page_count > files.MAX_PAGES:  # exact count: object streams hid pages
            return ScanReason.TOO_MANY_PAGES
        if doc.embfile_count():
            return ScanReason.EMBEDDED_FILE
        for xref in range(1, doc.xref_length()):  # type: ignore[no-untyped-call]
            # objects inside compressed object streams are read too
            obj = doc.xref_object(xref, compressed=True)  # type: ignore[no-untyped-call]
            if _PDF_EMBEDDED.search(obj):
                return ScanReason.EMBEDDED_FILE
            if _PDF_ACTIVE.search(obj):
                return ScanReason.ACTIVE_CONTENT
    return None


def _xlsx(data: bytes) -> ScanReason | None:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries = z.infolist()
        if any(e.flag_bits & 0x1 for e in entries):
            return ScanReason.ENCRYPTED
        if len(entries) > MAX_ENTRIES or sum(e.file_size for e in entries) > MAX_UNPACKED:
            return ScanReason.COMPRESSION_BOMB
        names = [e.filename.lower() for e in entries]
        types = z.read("[Content_Types].xml")
    if any(n.endswith("vbaproject.bin") or n.startswith("xl/activex/") for n in names):
        return ScanReason.ACTIVE_CONTENT
    if b"macroEnabled" in types or b"vbaProject" in types:
        return ScanReason.ACTIVE_CONTENT
    if any(n.startswith("xl/embeddings/") for n in names):
        return ScanReason.EMBEDDED_FILE
    return None


def _image(mime: str, data: bytes) -> ScanReason | None:
    if mime == "image/png":  # IHDR first, IEND last: nothing appended after the image
        intact = data[12:16] == b"IHDR" and data[-8:-4] == b"IEND"
    else:
        intact = data.rstrip(b"\0").endswith(b"\xff\xd9")
    return None if intact else ScanReason.CORRUPT


def _content(info: files.FileInfo, data: bytes) -> ScanReason | None:
    if info.source_kind == "pdf":
        return _pdf(data)
    if info.source_kind == "scan":
        return _image(info.mime, data)
    if info.mime == files.XLSX:
        return _xlsx(data)
    if data.startswith(b"#!") or _MARKUP.search(data[:65536]):  # CSV that is a script or page
        return ScanReason.ACTIVE_CONTENT
    return None


def _name(mime: str, file_name: str, declared: str | None) -> ScanReason | None:
    if PurePosixPath(file_name.lower()).suffix not in EXTENSIONS[mime]:
        return ScanReason.EXTENSION_MISMATCH
    sent = (declared or "").split(";")[0].strip().lower()
    if sent not in _GENERIC and sent not in _DECLARED[mime]:
        return ScanReason.MIME_MISMATCH
    return None


def scan(file_name: str, declared_mime: str | None, data: bytes) -> Verdict:
    """`file_name` is already sanitized (`upload.clean_name`); the content decides the type,
    the name and the declared MIME only have to agree with it. Danger beats a wrong name."""
    if not data:
        return _verdict(ScanReason.EMPTY_FILE)
    if len(data) > files.MAX_BYTES:
        return _verdict(ScanReason.FILE_TOO_LARGE)
    if reason := _by_magic(data):
        return _verdict(reason)
    try:
        info = files.inspect(data)
    except FileTooLarge as exc:
        pages = "max_pages" in exc.details
        return _verdict(ScanReason.TOO_MANY_PAGES if pages else ScanReason.FILE_TOO_LARGE)
    except UnsupportedFileType:
        return _verdict(_unsupported(data))
    if reason := _content(info, data) or _name(info.mime, file_name, declared_mime):
        return _verdict(reason)
    return Verdict(ScanStatus.CLEAN, None, info)
