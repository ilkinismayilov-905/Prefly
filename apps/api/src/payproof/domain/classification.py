"""Smart Upload classification (B-39b): which kind of document a CLEAN intake file is, from
deterministic signals — the file name and the heading of its text layer.

An AI suggestion (extraction provider) never decides alone: without a deterministic signal the
file stays UNKNOWN, and a suggestion that disagrees makes it UNKNOWN. UNKNOWN is never passed
on automatically; a person sets the kind. No calibrated model exists, so `confidence` is None."""

import re
from dataclasses import dataclass
from enum import StrEnum

TITLE_LINES = 3


class DocKind(StrEnum):
    INVOICE = "INVOICE"
    ORDER = "ORDER"
    DELIVERY_NOTE = "DELIVERY_NOTE"
    ATTACHMENT = "ATTACHMENT"
    UNKNOWN = "UNKNOWN"


class KindSource(StrEnum):
    FILE_NAME = "FILE_NAME"
    TEXT = "TEXT"
    MANUAL = "MANUAL"


# package document type of a kind (services.package_create.NewFile.doc_type)
DOC_TYPE = {DocKind.INVOICE: "invoice", DocKind.ORDER: "order", DocKind.DELIVERY_NOTE: "delivery"}

_START = r"(?<![^\W\d_])"  # not preceded by a letter
_END = r"(?![^\W\d_])"  # not followed by a letter
# (whole words, word stems — Azerbaijani adds suffixes)
_WORDS: dict[DocKind, tuple[tuple[str, ...], tuple[str, ...]]] = {
    DocKind.INVOICE: (("inv", "invoice"), ("faktura",)),
    DocKind.ORDER: (("po", "order"), ("sifariş", "sifaris", "purchase order")),
    DocKind.DELIVERY_NOTE: (("ts", "delivery"), ("təhvil", "tehvil", "delivery note")),
    DocKind.ATTACHMENT: (("attachment", "appendix"), ("əlavə", "elave", "müqavil", "muqavil")),
}
_PATTERNS = {
    kind: re.compile(
        "|".join([f"{_START}{re.escape(w)}{_END}" for w in words]
                 + [f"{_START}{re.escape(s)}" for s in stems])
    )
    for kind, (words, stems) in _WORDS.items()
}  # fmt: skip


@dataclass(frozen=True)
class Classification:
    kind: DocKind
    source: KindSource | None  # None: UNKNOWN
    suggested: DocKind | None = None  # the AI provider's suggestion, shown, never decisive
    confidence: str | None = None  # never invented: no calibrated model


def fold(text: str) -> str:
    return text.lower().replace("i̇", "i")  # "İ".lower() is "i" + a combining dot


def _kinds(text: str) -> set[DocKind]:
    folded = fold(text)
    return {kind for kind, p in _PATTERNS.items() if p.search(folded)}


def _title_kinds(text: str | None) -> set[DocKind]:
    """The first of the first lines that names a kind: the heading. Lower lines quote other
    documents ("Sifariş №: PO-328" on an invoice) and are not signals."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    return next((k for ln in lines[:TITLE_LINES] if (k := _kinds(ln))), set())


def classify(name: str, text: str | None, suggested: DocKind | None = None) -> Classification:
    by_name, by_title = _kinds(name.rsplit(".", 1)[0]), _title_kinds(text)
    unknown = Classification(DocKind.UNKNOWN, None, suggested)
    if len(by_name) > 1 or len(by_title) > 1 or (by_name and by_title and by_name != by_title):
        return unknown  # conflicting signals: a person decides
    found = by_name or by_title
    if not found:
        return unknown
    kind = next(iter(found))
    if suggested is not None and suggested not in (kind, DocKind.UNKNOWN):
        return unknown
    return Classification(kind, KindSource.FILE_NAME if by_name else KindSource.TEXT, suggested)
