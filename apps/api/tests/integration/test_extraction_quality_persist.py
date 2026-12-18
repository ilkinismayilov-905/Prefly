"""B-36: stored fields carry provenance and review reason; nothing uncited reaches the rules.
Versions come from the factories (no storage needed)."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.enums import DocumentStatus
from payproof.extraction.base import Evidence, ExtractionResult, InvoiceData, LineData
from payproof.extraction.persist import store
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    ExtractedField,
    ExtractedInvoice,
    ExtractedInvoiceLine,
    InvoicePackage,
)
from tests.integration.factories import Tenant, add, make_document, version

PO, QTY, PRICE = "invoice.po_ref", "invoice.lines[KY-10].qty", "invoice.lines[KY-10].unit_price"
CITED = tuple(Evidence(p, 1, f"quote {p}") for p in (PO, QTY, PRICE, "invoice.total"))
_LLM = {"model": "claude-x", "prompt_version": "b25-v1"}


def _inv(**over: object) -> InvoiceData:
    fields: dict[str, object] = {
        "po_ref": "PO-381",
        "po_raw": None,
        "currency": "AZN",
        "total": Decimal("1200.00"),
        "lines": (LineData("KY-10", Decimal(12), "ədəd", Decimal("100.00")),),
    }
    return InvoiceData(**{**fields, **over})  # type: ignore[arg-type]


async def _store(
    db: AsyncSession, t: Tenant, r: ExtractionResult, source_kind: str = "pdf"
) -> tuple[DocumentStatus, dict[str, ExtractedField], ExtractedInvoice]:
    doc = await make_document(db, t)
    v = version(doc, t, source_kind=source_kind)
    await add(db, v)
    bind_tenant(db, t.company.id)
    pkg = await db.get_one(InvoicePackage, doc.package_id)
    status = await store(db, v, pkg, r)
    rows = await db.scalars(
        select(ExtractedField).where(ExtractedField.document_version_id == v.id)
    )
    head = await db.scalar(
        select(ExtractedInvoice).where(ExtractedInvoice.document_version_id == v.id)
    )
    assert head is not None
    return status, {f.field_path: f for f in rows}, head


async def _line(db: AsyncSession, head: ExtractedInvoice) -> ExtractedInvoiceLine:
    li = await db.scalar(
        select(ExtractedInvoiceLine).where(ExtractedInvoiceLine.extracted_invoice_id == head.id)
    )
    assert li is not None
    return li


async def test_cited_mock_fields_are_extracted_with_provenance(db: AsyncSession, a: Tenant) -> None:
    status, fields, _ = await _store(db, a, ExtractionResult("mock", _inv(), evidence=CITED))
    assert status is DocumentStatus.EXTRACTED
    for f in fields.values():
        assert (f.source_type, f.adapter_version, f.confidence) == ("mock", "mock@1", None)
        assert (f.review_status, f.review_reason, f.previous_value) == ("EXTRACTED", None, None)


async def test_llm_fields_record_model_and_prompt_version(db: AsyncSession, a: Tenant) -> None:
    meta = {"source": "llm", "model": "claude-x", "prompt_version": "b25-v1"}
    r = ExtractionResult("llm", _inv(), evidence=CITED, meta=meta)
    _, fields, _ = await _store(db, a, r)
    assert {(f.source_type, f.adapter_version, f.confidence) for f in fields.values()} == {
        ("llm", "claude-x@b25-v1", None)  # never the model's own probability
    }


async def test_pdf_adapter_on_a_scan_is_ocr(db: AsyncSession, a: Tenant) -> None:
    _, fields, _ = await _store(db, a, ExtractionResult("pdf", _inv(), evidence=CITED), "scan")
    assert {f.source_type for f in fields.values()} == {"ocr"}


async def test_uncited_line_value_needs_review_and_is_unknown_for_rules(
    db: AsyncSession, a: Tenant
) -> None:
    r = ExtractionResult("llm", _inv(), evidence=CITED[:2] + CITED[3:], meta=_LLM)
    status, fields, head = await _store(db, a, r)
    assert status is DocumentStatus.REVIEW_REQUIRED
    price = fields[PRICE]
    assert (price.review_status, price.review_reason) == ("REVIEW_REQUIRED", "MISSING_EVIDENCE")
    assert (price.raw_value, price.normalized_value) == ("100.00", None)
    assert (await _line(db, head)).unit_price is None  # R-005 sees UNKNOWN, never PASS


async def test_contradictory_lines_are_stored_once_for_review(db: AsyncSession, a: Tenant) -> None:
    lines = (
        LineData("KY-10", Decimal(12), "ədəd", Decimal("100.00")),
        LineData("KY-10", Decimal(15), "ədəd", Decimal("100.00")),
    )
    r = ExtractionResult("llm", _inv(lines=lines), evidence=CITED, meta=_LLM)
    status, fields, head = await _store(db, a, r)
    assert status is DocumentStatus.REVIEW_REQUIRED
    qty = fields[QTY]
    assert (qty.review_reason, qty.raw_value, qty.normalized_value) == (
        "CONTRADICTORY",
        "12 / 15",
        None,
    )
    assert (await _line(db, head)).qty is None


async def test_provider_error_creates_no_values(db: AsyncSession, a: Tenant) -> None:
    inv = _inv(
        po_ref=None,
        total=None,
        lines=(LineData("KY-10", None, "ədəd", None),),
        unreadable=frozenset({PO, QTY, PRICE}),
    )
    meta = {"source": "mock", "fallback": "APIConnectionError", **_LLM}
    status, fields, head = await _store(db, a, ExtractionResult("mock", inv, meta=meta))
    assert status is DocumentStatus.REVIEW_REQUIRED
    assert {(f.review_reason, f.normalized_value, f.confidence) for f in fields.values()} == {
        ("PROVIDER_ERROR", None, None)
    }
    li = await _line(db, head)
    assert (head.po_ref, head.total, li.qty, li.unit_price) == (None, None, None, None)
