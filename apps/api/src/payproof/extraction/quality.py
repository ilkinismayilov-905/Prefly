"""B-36: extraction quality per field — where a value came from and why a person must look at
it (docs/architecture/extraction-quality.md). Pure: no I/O.

A flagged critical value is never handed to the rules: it stays in `raw` for the reviewer and
the rules see it as unread (UNKNOWN), so a value without a source can never produce a PASS.
There is no calibrated confidence yet, so none is produced here."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Literal

from payproof.domain.rules.paths import INVOICE_PO, INVOICE_TOTAL, line
from payproof.extraction.base import ExtractionResult, InvoiceData, LineData

SourceType = Literal["pdf_text", "ocr", "llm", "mock", "manual"]
ReviewReason = Literal["UNREADABLE", "MISSING_EVIDENCE", "CONTRADICTORY", "PROVIDER_ERROR"]
MOCK_VERSION = "mock@1"
PDF_VERSION = "pdf_text@1"


@dataclass(frozen=True)
class FieldRow:
    """One editable field: `raw` as read, `value` for the rules (None when flagged)."""

    path: str
    raw: str | None
    value: str | None
    reason: ReviewReason | None


def provenance(r: ExtractionResult, *, scanned: bool) -> tuple[SourceType, str]:
    """`source_type` and `adapter_version` of every field of this result."""
    if r.source == "llm":
        return "llm", f"{r.meta['model']}@{r.meta['prompt_version']}"  # checked by validate()
    if r.source == "pdf":
        return ("ocr" if scanned else "pdf_text"), PDF_VERSION
    return "mock", MOCK_VERSION  # also the LLM fallback: the values are blank, see PROVIDER_ERROR


def _text(value: object) -> str | None:
    return None if value is None else str(value)


def _merge(values: Iterable[Decimal | None]) -> tuple[Decimal | None, str | None, bool]:
    """(value, raw, contradictory) of one attribute over copies of the same line."""
    seen = list(dict.fromkeys(values))
    if len(seen) == 1:
        return seen[0], _text(seen[0]), False
    return None, " / ".join(_text(v) or "?" for v in seen), True


def _dedupe(lines: tuple[LineData, ...]) -> tuple[list[LineData], dict[str, str | None]]:
    """One line per product code; a different second reading of a value is a contradiction:
    the value is dropped and its readings are kept as raw text."""
    groups: dict[str, list[LineData]] = {}
    for li in lines:
        groups.setdefault(li.product_code, []).append(li)
    out, contradictory = [], {}
    for code, copies in groups.items():
        qty, qty_raw, qty_bad = _merge(li.qty for li in copies)
        price, price_raw, price_bad = _merge(li.unit_price for li in copies)
        units = {li.unit for li in copies}
        unit = units.pop() if len(units) == 1 else None  # unit None → R-004 UNKNOWN
        out.append(LineData(code, qty, unit, price))
        if qty_bad:
            contradictory[line("invoice", code, "qty")] = qty_raw
        if price_bad:
            contradictory[line("invoice", code, "unit_price")] = price_raw
    return out, contradictory


def assess(r: ExtractionResult) -> tuple[InvoiceData, list[FieldRow]]:
    """The invoice the rules may use, and the editable fields (PO, then qty + unit price per
    line). Call after `validate()`; requires `r.invoice`."""
    inv = r.invoice
    assert inv is not None  # noqa: S101 — the caller stores only invoice results here
    lines, contradictory = _dedupe(inv.lines)
    cited = {e.field_path for e in r.evidence if e.quote.strip()}
    provider_error = "fallback" in r.meta

    def reason(path: str, value: object) -> ReviewReason | None:
        if provider_error:
            return "PROVIDER_ERROR"
        if path in contradictory:
            return "CONTRADICTORY"
        if path in inv.unreadable or (value is None and path != INVOICE_PO):
            return "UNREADABLE"  # an absent PO is a fact for R-001, not a reading problem
        if value is not None and path not in cited:
            return "MISSING_EVIDENCE"
        return None

    po_unread = INVOICE_PO in inv.unreadable
    rows = [FieldRow(INVOICE_PO, inv.po_raw if po_unread else inv.po_ref, inv.po_ref, None)]
    for li in lines:
        for attr, value in (("qty", li.qty), ("unit_price", li.unit_price)):
            path = line("invoice", li.product_code, attr)
            raw = contradictory[path] if path in contradictory else _text(value)
            rows.append(FieldRow(path, raw, _text(value), None))
    rows = [replace(f, reason=reason(f.path, f.value)) for f in rows]
    flagged = {f.path for f in rows if f.reason}
    rows = [replace(f, value=None) if f.path in flagged else f for f in rows]

    po_flagged = INVOICE_PO in flagged
    trusted = InvoiceData(
        po_ref=None if po_flagged else inv.po_ref,
        po_raw=inv.po_raw if po_unread or not po_flagged else inv.po_ref,
        currency=inv.currency,
        total=inv.total if INVOICE_TOTAL in cited else None,  # no editable total field
        lines=tuple(
            replace(
                li,
                qty=None if line("invoice", li.product_code, "qty") in flagged else li.qty,
                unit_price=None
                if line("invoice", li.product_code, "unit_price") in flagged
                else li.unit_price,
            )
            for li in lines
        ),
        unreadable=frozenset(flagged),
    )
    return trusted, rows
