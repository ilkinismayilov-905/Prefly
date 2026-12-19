"""Synthetic PDFs for upload tests (PyMuPDF has no type hints)."""

from typing import Any

import pymupdf


def pdf(pages: int = 1, catalog: dict[str, str] | None = None, **save: Any) -> bytes:
    """`catalog`: extra keys of the document catalog, e.g. an `OpenAction`; `save`: options of
    `tobytes` (encryption, object streams …)."""
    doc = pymupdf.open()  # type: ignore[no-untyped-call]
    for _ in range(pages):
        doc.new_page()
    for key, value in (catalog or {}).items():
        doc.xref_set_key(doc.pdf_catalog(), key, value)  # type: ignore[no-untyped-call]
    return bytes(doc.tobytes(**save))  # type: ignore[no-untyped-call]


def pdf_with_attachment() -> bytes:
    doc = pymupdf.open()  # type: ignore[no-untyped-call]
    doc.new_page()
    doc.embfile_add("a.txt", b"hi")
    return bytes(doc.tobytes())  # type: ignore[no-untyped-call]


JS = {"OpenAction": "<</S/JavaScript/JS(app.alert(1))>>"}
LOCKED: dict[str, Any] = {
    "encryption": pymupdf.PDF_ENCRYPT_AES_256,
    "user_pw": "u",
    "owner_pw": "o",
}
