"""B-36: adapter output is type-checked before anything is stored (mock and LLM alike)."""

import datetime as dt
import uuid
from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest

from payproof.extraction.base import (
    DeliveryData,
    Evidence,
    ExtractionResult,
    InvalidExtraction,
    InvoiceData,
    LineData,
    validate,
)

LINE = LineData("KY-10", Decimal(12), "ədəd", Decimal("100.00"))
INV = InvoiceData("PO-381", None, "AZN", Decimal("1200.00"), (LINE,))
DELIVERY = DeliveryData("TS-1", "PO-381", uuid.uuid4(), True, dt.date(2026, 11, 3), (LINE,))
LLM_META = {"model": "claude-x", "prompt_version": "b25-v1"}


def _ok(**over: object) -> ExtractionResult:
    fields: dict[str, object] = {
        "source": "mock",
        "invoice": INV,
        "delivery": DELIVERY,
        "evidence": (Evidence("invoice.po_ref", 1, "Sifariş №: PO-381"),),
    }
    return ExtractionResult(**{**fields, **over})  # type: ignore[arg-type]


def _ill(obj: Any, **over: Any) -> Any:
    """`replace` with a wrongly typed value, as an untyped adapter might produce."""
    return replace(obj, **over)


def test_well_typed_mock_and_llm_results_pass() -> None:
    validate(_ok(), pages=1)
    validate(_ok(source="llm", meta=LLM_META), pages=1)


@pytest.mark.parametrize(
    "bad",
    [
        _ok(source="ocr"),
        _ok(source="llm"),  # no model / prompt version: provenance unknown
        _ok(meta={"model": 1}),
        _ok(invoice=_ill(INV, po_ref=381)),
        _ok(invoice=_ill(INV, total=1200.0)),  # float money
        _ok(invoice=replace(INV, total=Decimal("NaN"))),
        _ok(invoice=_ill(INV, lines=[LINE])),  # not a tuple
        _ok(invoice=replace(INV, lines=(_ill(LINE, qty=12),))),
        _ok(invoice=replace(INV, lines=(_ill(LINE, unit_price="100.00"),))),
        _ok(invoice=replace(INV, unreadable=frozenset({"invoice.iban"}))),
        _ok(invoice={"po_ref": "PO-381"}),
        _ok(delivery=_ill(DELIVERY, signed="yes")),
        _ok(delivery=_ill(DELIVERY, customer_id="c1")),
        _ok(delivery=_ill(DELIVERY, delivery_date="2026-11-03")),
        _ok(evidence=(Evidence("invoice.po_ref", True, "x"),)),  # bool is not a page
        _ok(evidence=(Evidence("invoice.po_ref", 1, ""),)),
        _ok(evidence=({"field_path": "invoice.po_ref"},)),
        _ok(warnings=(1,)),
    ],
)
def test_malformed_output_is_rejected(bad: ExtractionResult) -> None:
    with pytest.raises(InvalidExtraction):
        validate(bad, pages=1)
