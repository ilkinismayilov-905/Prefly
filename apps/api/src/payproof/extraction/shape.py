"""B-36: typed check of an adapter's output (mock, PDF text, LLM). Python dataclasses do not
enforce their annotations, so a wrongly typed value (a float amount, a string flag, a page
`True`) is rejected here as `InvalidExtraction` before `validate()` checks ranges and sources."""

import datetime as dt
import uuid
from collections.abc import Callable, Mapping
from decimal import Decimal
from typing import Any

from payproof.extraction.base import (
    DeliveryData,
    Evidence,
    ExtractionResult,
    InvalidExtraction,
    InvoiceData,
    LineData,
)

_SOURCES = ("mock", "pdf", "llm")
_LLM_META = ("model", "prompt_version")  # → `adapter_version` of every field


def _bad(what: str) -> InvalidExtraction:
    return InvalidExtraction(f"malformed extraction output: {what}")  # names only, no values


def _opt(value: Any, kind: type | tuple[type, ...], what: str) -> None:
    if value is not None and not isinstance(value, kind):
        raise _bad(what)


def _amount(value: Any, what: str) -> None:
    _opt(value, Decimal, what)
    if value is not None and not value.is_finite():
        raise _bad(what)


def _tuple(value: Any, item: type, what: str) -> None:
    if not isinstance(value, tuple) or not all(isinstance(x, item) for x in value):
        raise _bad(what)


def _lines(lines: Any, what: str) -> None:
    _tuple(lines, LineData, f"{what} lines")
    for li in lines:
        if not isinstance(li.product_code, str):
            raise _bad(f"{what} product code")
        _amount(li.qty, f"{what} qty")
        _opt(li.unit, str, f"{what} unit")
        _amount(li.unit_price, f"{what} unit price")


def _invoice(inv: Any, known: Callable[[str], bool]) -> None:
    if not isinstance(inv, InvoiceData):
        raise _bad("invoice")
    for name in ("po_ref", "po_raw", "currency"):
        _opt(getattr(inv, name), str, f"invoice {name}")
    _amount(inv.total, "invoice total")
    _lines(inv.lines, "invoice")
    unread = inv.unreadable
    if not isinstance(unread, frozenset) or not all(
        isinstance(p, str) and known(p) for p in unread
    ):
        raise _bad("invoice unreadable fields")


def _delivery(d: Any) -> None:
    if not isinstance(d, DeliveryData):
        raise _bad("delivery")
    _opt(d.note_number, str, "delivery note number")
    _opt(d.po_ref, str, "delivery po_ref")
    _opt(d.customer_id, uuid.UUID, "delivery customer")
    _opt(d.signed, bool, "delivery signature")
    _opt(d.delivery_date, dt.date, "delivery date")
    _lines(d.lines, "delivery")


def _evidence(evidence: Any) -> None:
    _tuple(evidence, Evidence, "evidence")
    for e in evidence:
        if not isinstance(e.field_path, str) or isinstance(e.page, bool):
            raise _bad("evidence")
        if not isinstance(e.page, int) or not isinstance(e.quote, str) or not e.quote.strip():
            raise _bad("evidence page or quote")
        if e.bbox is not None and (
            not isinstance(e.bbox, tuple)
            or len(e.bbox) != 4
            or not all(isinstance(x, int | float) and not isinstance(x, bool) for x in e.bbox)
        ):
            raise _bad("evidence bbox")


def check_types(r: ExtractionResult, known: Callable[[str], bool]) -> None:
    """`known`: whether a field path is one extraction may write (base._known)."""
    if r.source not in _SOURCES:
        raise _bad("source")
    meta = r.meta
    if not isinstance(meta, Mapping) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in meta.items()
    ):
        raise _bad("meta")
    if r.source == "llm" and not all(meta.get(k) for k in _LLM_META):
        raise _bad("llm result without model and prompt version")
    _tuple(r.warnings, str, "warnings")
    _evidence(r.evidence)
    if r.invoice is not None:
        _invoice(r.invoice, known)
    if r.delivery is not None:
        _delivery(r.delivery)
