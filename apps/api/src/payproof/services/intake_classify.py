"""Smart Upload classification (B-39b): each CLEAN, not yet classified file of a session gets a
kind (domain.classification), its identifiers and the customers its text points to. The text
layer comes from the existing PDF adapter; the AI provider only suggests (mock: demo sets).
Neither the text nor the identifiers are logged. A person can set the kind by hand."""

import asyncio
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput, NotFound
from payproof.core.i18n import Msg
from payproof.core.settings import get_settings
from payproof.domain.classification import DocKind, KindSource, classify, fold
from payproof.domain.grouping import CustomerReason
from payproof.domain.identifiers import identifiers
from payproof.domain.intake import ScanStatus
from payproof.extraction.mock import IntakeHint, intake_hint
from payproof.extraction.pdf import pdf_pages
from payproof.repositories.models import Company, Customer, UploadSession, UploadSessionFile
from payproof.services.audit import record
from payproof.services.intake import files_of
from payproof.storage.s3 import Storage

MIN_NAME = 4  # shorter customer names are not searched in the text
ALREADY_CONFIRMED = "ALREADY_CONFIRMED"  # 409 details.reason (no new error code)
NOT_CLASSIFIABLE = Msg(
    "Bu fayl təsnif edilə bilməz (təmiz deyil və ya silinib).",
    "This file cannot be classified (not clean or already removed).",
)
CONFIRMED = Msg(
    "Fayl artıq paketə ötürülüb; növünü dəyişmək olmaz.",
    "The file is already in a package; its kind cannot be changed.",
)


def classifiable(row: UploadSessionFile) -> bool:
    return row.status == ScanStatus.CLEAN and bool(row.storage_key) and row.purged_at is None


async def _text(data: bytes) -> str | None:
    """The PDF text layer (existing adapter); other files have none here."""
    if not data.startswith(b"%PDF-"):
        return None
    pages = await asyncio.to_thread(pdf_pages, data)
    return "\n".join(pages) or None


def _hint(file_name: str) -> IntakeHint | None:
    return intake_hint(file_name) if get_settings().ai_provider == "mock" else None


def _customer_hits(
    text: str | None, voens: tuple[str, ...], hint: IntakeHint | None, customers: list[Customer]
) -> list[dict[str, str]]:
    folded = fold(text or "")
    hits: list[tuple[uuid.UUID, CustomerReason]] = []
    for c in customers:
        if c.voen in voens:
            hits.append((c.id, CustomerReason.VOEN))
        if len(c.name) >= MIN_NAME and fold(c.name) in folded:
            hits.append((c.id, CustomerReason.NAME))
        if hint and c.voen == hint.voen:
            hits.append((c.id, CustomerReason.AI_SUGGESTION))
    return [{"customer_id": str(cid), "reason": r.value} for cid, r in hits]


async def _facts(
    row: UploadSessionFile, data: bytes, customers: list[Customer], own_voen: str
) -> tuple[DocKind, KindSource | None, DocKind | None, dict[str, Any]]:
    text = await _text(data)
    hint = _hint(row.file_name)
    suggested = DocKind(hint.kind) if hint and hint.kind else None
    c = classify(row.file_name, text, suggested)
    ids = identifiers(row.file_name, text)
    voens = tuple(v for v in ids.voens if v != own_voen)  # the seller is not the customer
    facts = {
        "invoice_number": ids.invoice_number,
        "po_number": ids.po_number,
        "issued_on": ids.issued_on.isoformat() if ids.issued_on else None,
        "hint": None if hint is None else {
            "set": hint.set_id, "invoice_number": hint.invoice_number,
            "po_number": hint.po_number, "invoice_date": hint.invoice_date,
        },
        "customers": _customer_hits(text, voens, hint, customers),
    }  # fmt: skip
    return c.kind, c.source, c.suggested, facts


async def classify_session(
    session: AsyncSession, storage: Storage, upload: UploadSession
) -> list[UploadSessionFile]:
    """Classifies the files not classified yet (a manual kind is kept); `upload` locked."""
    rows = await files_of(session, upload)
    todo = [r for r in rows if r.kind is None and classifiable(r)]
    if todo:
        live = select(Customer).where(Customer.archived_at.is_(None))  # tenant-bound
        customers = list(await session.scalars(live))
        own_voen = await session.scalar(select(Company.voen).where(Company.id == upload.company_id))
        for row in todo:
            data = await storage.get(row.storage_key or "")
            row.kind, source, suggested, row.facts = await _facts(
                row, data, customers, own_voen or ""
            )
            row.kind_source = source.value if source else None
            row.suggested_kind = suggested.value if suggested else None
        await session.flush()
    await session.commit()
    return rows


async def set_kind(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    upload: UploadSession,
    file_id: uuid.UUID,
    kind: DocKind,
) -> None:
    """A person's decision (`upload` locked). The identifiers stay; the kind is MANUAL."""
    row = await session.scalar(
        select(UploadSessionFile).where(
            UploadSessionFile.id == file_id, UploadSessionFile.session_id == upload.id
        )
    )
    if row is None:
        raise NotFound
    if not classifiable(row):
        raise InvalidInput(NOT_CLASSIFIABLE, {"fields": {"file_id": "not_clean"}})
    if row.package_id is not None:
        raise Conflict(CONFIRMED, {"reason": ALREADY_CONFIRMED, "package_id": str(row.package_id)})
    previous = row.kind
    row.kind, row.kind_source = kind.value, KindSource.MANUAL.value
    row.facts = row.facts or {"customers": []}
    await record(
        session, actor_id=actor_id, action="intake.kind_set",
        message=f"Yükləmə faylının növü əl ilə təyin edildi: {kind.value}",
        object_type="upload_session_file", object_id=row.id,
        detail={"session_id": str(upload.id), "from": previous, "to": kind.value},
    )  # fmt: skip
    await session.commit()
