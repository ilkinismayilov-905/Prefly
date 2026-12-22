"""Integration tests for contract PDF upload, versioning, and review routing."""

import datetime as dt
import uuid

import pymupdf
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput, UnsupportedFileType
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent, ContractReviewItem, CustomerContract
from payproof.services.contract_upload import upload_contract
from tests.integration.factories import make_tenant

pytestmark = pytest.mark.asyncio

TODAY, EFF_FROM, EFF_TO = dt.date(2026, 6, 1), dt.date(2026, 1, 1), dt.date(2026, 12, 31)


class FakeStorage:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    async def put(self, key: str, data: bytes, mime: str) -> None:
        self.objects[key] = (data, mime)

    async def get(self, key: str) -> bytes:
        return self.objects[key][0]

    async def delete(self, key: str) -> None:
        self.objects.pop(key, None)


def _pdf(*pages: str) -> bytes:
    doc = pymupdf.open()  # type: ignore[no-untyped-call]
    try:
        for text in pages:
            doc.new_page().insert_text((72, 72), text)
        return bytes(doc.tobytes())  # type: ignore[no-untyped-call]
    finally:
        doc.close()  # type: ignore[no-untyped-call]


async def _ctx(db: AsyncSession) -> dict[str, uuid.UUID]:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    return {"actor_id": t.user.id, "company_id": t.company.id, "customer_id": t.customer.id}


async def _up(
    db: AsyncSession,
    storage: FakeStorage,
    ctx: dict[str, uuid.UUID],
    data: bytes,
    name: str = "c.pdf",
    eff_from: dt.date = EFF_FROM,
    eff_to: dt.date | None = EFF_TO,
) -> CustomerContract:
    return await upload_contract(
        db,
        storage,
        **ctx,
        data=data,
        filename=name,
        effective_from=eff_from,
        effective_to=eff_to,
        today=TODAY,
    )


async def test_version_bump_and_supersede(db: AsyncSession) -> None:
    ctx, storage = await _ctx(db), FakeStorage()
    pdf1, pdf2 = _pdf("Price: 1000.00"), _pdf("Price: 1100.00")
    v1 = await _up(db, storage, ctx, pdf1, "c1.pdf")
    assert (v1.version, v1.status, v1.content_type) == (1, "ACTIVE", "application/pdf")
    assert v1.storage_key == f"contracts/{ctx['company_id']}/{ctx['customer_id']}/{v1.sha256}.pdf"
    assert await storage.get(v1.storage_key) == pdf1
    v2 = await _up(db, storage, ctx, pdf2, "c2.pdf")
    await db.refresh(v1)
    assert (v2.version, v2.status, v1.status) == (2, "ACTIVE", "SUPERSEDED")
    ev = await db.scalar(select(AuditEvent).where(AuditEvent.object_id == v2.id))
    assert ev is not None and ev.action == "contract.uploaded"
    assert (ev.detail["version"], ev.detail["sha256"], ev.detail["filename"]) == (
        2,
        v2.sha256,
        "c2.pdf",
    )


async def test_duplicate_sha_refused(db: AsyncSession) -> None:
    ctx, storage = await _ctx(db), FakeStorage()
    data = _pdf("Price: 1000.00")
    v1 = await _up(db, storage, ctx, data, "c1.pdf")
    with pytest.raises(Conflict) as exc:
        await _up(db, storage, ctx, data, "dup.pdf")
    assert exc.value.details == {"contract_id": str(v1.id), "version": 1}


async def test_non_pdf_and_bad_dates(db: AsyncSession) -> None:
    ctx, storage = await _ctx(db), FakeStorage()
    with pytest.raises(UnsupportedFileType):
        await _up(db, storage, ctx, b"\x89PNG\r\n\x1a\n" + b"\x00" * 16, "a.png")
    with pytest.raises(InvalidInput) as exc:
        await _up(db, storage, ctx, _pdf("Price: 1000.00"), "bad.pdf", EFF_TO, EFF_FROM)
    assert "effective_to" in exc.value.details["fields"] and not storage.objects


async def test_conflict_and_expired_items(db: AsyncSession) -> None:
    ctx, storage = await _ctx(db), FakeStorage()
    c1 = await _up(db, storage, ctx, _pdf("Price: 1000.00", "Price: 1250.00"), "conf.pdf")
    q1 = select(ContractReviewItem).where(ContractReviewItem.contract_id == c1.id)
    assert any(i.reason == "CONFLICT" and i.page == 1 for i in (await db.scalars(q1)).all())
    c2 = await _up(
        db,
        storage,
        ctx,
        _pdf("Price: 900.00"),
        "exp.pdf",
        dt.date(2025, 1, 1),
        dt.date(2025, 12, 31),
    )
    q2 = select(ContractReviewItem).where(ContractReviewItem.contract_id == c2.id)
    assert any(i.reason == "EXPIRED" for i in (await db.scalars(q2)).all())
