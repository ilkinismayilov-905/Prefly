"""B-36: per-field provenance and review reasons, decided before anything is stored."""

from decimal import Decimal

import pytest

from payproof.extraction.base import Evidence, ExtractionResult, InvoiceData, LineData
from payproof.extraction.quality import FieldRow, assess, provenance

PO, QTY, PRICE = "invoice.po_ref", "invoice.lines[KY-10].qty", "invoice.lines[KY-10].unit_price"
LINE = LineData("KY-10", Decimal(12), "ədəd", Decimal("100.00"))


def _inv(*lines: LineData, **over: object) -> InvoiceData:
    fields: dict[str, object] = {
        "po_ref": "PO-381",
        "po_raw": None,
        "currency": "AZN",
        "total": Decimal("1200.00"),
        "lines": lines or (LINE,),
    }
    return InvoiceData(**{**fields, **over})  # type: ignore[arg-type]


def _cited(*paths: str) -> tuple[Evidence, ...]:
    return tuple(Evidence(p, 1, f"quote of {p}") for p in paths)


ALL = (PO, QTY, PRICE, "invoice.total")


def _rows(r: ExtractionResult) -> dict[str, FieldRow]:
    return {f.path: f for f in assess(r)[1]}


def test_cited_values_need_no_review() -> None:
    inv, rows = assess(ExtractionResult("mock", invoice=_inv(), evidence=_cited(*ALL)))
    assert {p: f.reason for p, f in _rows_of(rows).items()} == {PO: None, QTY: None, PRICE: None}
    assert _rows_of(rows)[PRICE].value == "100.00"
    assert inv.lines == (LINE,) and inv.total == Decimal("1200.00") and not inv.unreadable


def _rows_of(rows: list[FieldRow]) -> dict[str, FieldRow]:
    return {f.path: f for f in rows}


def test_unread_po_is_unreadable_and_keeps_the_printed_text() -> None:
    inv = _inv(po_ref=None, po_raw="PO-3?7", unreadable=frozenset({PO}))
    rows = _rows(ExtractionResult("mock", invoice=inv, evidence=_cited(*ALL)))
    assert (rows[PO].raw, rows[PO].value, rows[PO].reason) == ("PO-3?7", None, "UNREADABLE")


def test_a_line_value_that_was_not_read_is_unreadable() -> None:
    inv = _inv(LineData("KY-10", None, "ədəd", Decimal("100.00")))
    rows = _rows(ExtractionResult("pdf", invoice=inv, evidence=_cited(*ALL)))
    assert (rows[QTY].value, rows[QTY].reason) == (None, "UNREADABLE")


def test_a_po_that_is_simply_absent_is_a_fact_not_a_review() -> None:
    rows = _rows(ExtractionResult("pdf", invoice=_inv(po_ref=None), evidence=_cited(*ALL)))
    assert rows[PO].reason is None  # R-001 decides on the missing PO


@pytest.mark.parametrize("path", [PO, QTY, PRICE])
def test_critical_value_without_evidence_is_not_trusted(path: str) -> None:
    r = ExtractionResult("llm", invoice=_inv(), evidence=_cited(*(p for p in ALL if p != path)))
    inv, rows = assess(r)
    row = _rows_of(rows)[path]
    assert row.reason == "MISSING_EVIDENCE" and row.value is None and row.raw is not None
    assert path in inv.unreadable  # the rules see UNKNOWN, never the uncited value
    li = inv.lines[0]
    assert (inv.po_ref, li.qty, li.unit_price).count(None) == 1


def test_uncited_po_is_shown_as_printed_text() -> None:
    inv, _ = assess(ExtractionResult("llm", invoice=_inv(), evidence=_cited(QTY, PRICE)))
    assert (inv.po_ref, inv.po_raw) == (None, "PO-381")


def test_uncited_total_is_not_used() -> None:
    inv, _ = assess(ExtractionResult("llm", invoice=_inv(), evidence=_cited(PO, QTY, PRICE)))
    assert inv.total is None


def test_blank_quote_is_no_evidence() -> None:
    ev = (*_cited(PO, PRICE, "invoice.total"), Evidence(QTY, 1, "  "))
    assert _rows(ExtractionResult("mock", invoice=_inv(), evidence=ev))[QTY].reason == (
        "MISSING_EVIDENCE"
    )


def test_same_line_twice_with_different_values_is_contradictory() -> None:
    other = LineData("KY-10", Decimal(15), "ədəd", Decimal("100.00"))
    inv, rows = assess(ExtractionResult("llm", invoice=_inv(LINE, other), evidence=_cited(*ALL)))
    by = _rows_of(rows)
    assert len(rows) == 3  # one row per path: the unique constraint holds
    assert (by[QTY].reason, by[QTY].value, by[QTY].raw) == ("CONTRADICTORY", None, "12 / 15")
    assert by[PRICE].reason is None  # both copies agree on the price
    assert len(inv.lines) == 1 and inv.lines[0].qty is None
    assert inv.lines[0].unit_price == Decimal("100.00")


def test_identical_duplicate_lines_collapse_without_review() -> None:
    _, rows = assess(ExtractionResult("llm", invoice=_inv(LINE, LINE), evidence=_cited(*ALL)))
    assert [(f.path, f.reason) for f in rows] == [(PO, None), (QTY, None), (PRICE, None)]


def test_provider_error_marks_every_field_and_invents_nothing() -> None:
    blank = LineData("KY-10", None, "ədəd", None)
    inv = _inv(blank, po_ref=None, total=None, unreadable=frozenset({PO, QTY, PRICE}))
    r = ExtractionResult("mock", invoice=inv, meta={"fallback": "no_api_key", "model": "m"})
    out, rows = assess(r)
    assert {f.reason for f in rows} == {"PROVIDER_ERROR"}
    assert all(f.value is None for f in rows)
    assert (out.po_ref, out.total, out.lines[0].qty, out.lines[0].unit_price) == (None,) * 4


@pytest.mark.parametrize(
    ("source", "meta", "scanned", "expected"),
    [
        ("mock", {}, False, ("mock", "mock@1")),
        ("mock", {}, True, ("mock", "mock@1")),
        ("pdf", {}, False, ("pdf_text", "pdf_text@1")),
        ("pdf", {}, True, ("ocr", "pdf_text@1")),
        (
            "llm",
            {"model": "claude-x", "prompt_version": "b25-v1"},
            False,
            ("llm", "claude-x@b25-v1"),
        ),
        ("mock", {"fallback": "no_api_key", "model": "claude-x"}, False, ("mock", "mock@1")),
    ],
)
def test_provenance(
    source: str, meta: dict[str, str], scanned: bool, expected: tuple[str, str]
) -> None:
    r = ExtractionResult(source, meta=meta)  # type: ignore[arg-type]
    assert provenance(r, scanned=scanned) == expected
