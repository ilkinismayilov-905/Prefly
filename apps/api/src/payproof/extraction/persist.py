"""Store a validated extraction result for one document version: invoice/delivery rows, the
editable fields, and the evidence (page + quote) behind each critical value."""

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.enums import DocumentStatus
from payproof.extraction.base import DeliveryData, ExtractionResult
from payproof.extraction.quality import assess, provenance
from payproof.repositories.models import (
    DeliveryNote,
    DeliveryNoteLine,
    DocumentVersion,
    EvidenceRef,
    ExtractedField,
    ExtractedInvoice,
    ExtractedInvoiceLine,
    InvoicePackage,
)


async def _invoice(
    s: AsyncSession, v: DocumentVersion, pkg: InvoicePackage, r: ExtractionResult
) -> bool:
    """Returns whether any field needs a person (B-36 review reason)."""
    inv, rows = assess(r)  # flagged values are already blanked for the rules
    source_type, adapter_version = provenance(r, scanned=v.source_kind == "scan")
    head = ExtractedInvoice(
        company_id=v.company_id,
        document_version_id=v.id,
        po_ref=inv.po_ref,
        po_raw=inv.po_raw,
        total=inv.total,
        currency=inv.currency,
    )
    s.add(head)
    await s.flush()
    s.add_all(
        ExtractedInvoiceLine(
            company_id=v.company_id,
            extracted_invoice_id=head.id,
            product_code=li.product_code,
            qty=li.qty,
            unit=li.unit,
            unit_price=li.unit_price,
        )
        for li in inv.lines
    )
    s.add_all(
        ExtractedField(
            company_id=v.company_id,
            document_version_id=v.id,
            field_path=f.path,
            raw_value=f.raw,
            normalized_value=f.value,
            review_status="REVIEW_REQUIRED" if f.reason else "EXTRACTED",
            review_reason=f.reason,
            source_type=source_type,
            adapter_version=adapter_version,
            confidence=None,  # no calibration exists: never a made-up or model-reported number
        )
        for f in rows
    )
    if inv.currency:
        pkg.currency = inv.currency  # the invoice is the source of the package currency
    return any(f.reason for f in rows)


async def _delivery(s: AsyncSession, v: DocumentVersion, d: DeliveryData) -> None:
    note = DeliveryNote(
        company_id=v.company_id,
        document_version_id=v.id,
        note_number=d.note_number,
        po_ref=d.po_ref,
        customer_id=d.customer_id,
        signed=d.signed,
        delivery_date=d.delivery_date,
    )
    s.add(note)
    await s.flush()
    s.add_all(
        DeliveryNoteLine(
            company_id=v.company_id,
            delivery_note_id=note.id,
            product_code=li.product_code,
            qty=li.qty,
        )
        for li in d.lines
    )


async def store(
    s: AsyncSession, v: DocumentVersion, pkg: InvoicePackage, r: ExtractionResult
) -> DocumentStatus:
    """Call after `validate()`. REVIEW_REQUIRED when a critical field has a review reason
    (unread, uncited, contradictory) or the provider was unavailable."""
    review = r.needs_review
    if r.invoice:
        review = await _invoice(s, v, pkg, r) or review
    if r.delivery:
        await _delivery(s, v, r.delivery)
    s.add_all(
        EvidenceRef(
            company_id=v.company_id,
            document_version_id=v.id,
            field_path=e.field_path,
            page=e.page,
            quote=e.quote,
            bbox=list(e.bbox) if e.bbox else None,
        )
        for e in r.evidence
    )
    await s.flush()
    return DocumentStatus.REVIEW_REQUIRED if review else DocumentStatus.EXTRACTED
