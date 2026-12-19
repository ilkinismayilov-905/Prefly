"""Smart Upload classification (B-39b): CLEAN files only, deterministic first, the AI provider
only suggests, a person may set the kind; nothing of the text reaches the logs."""

import logging
from collections.abc import AsyncIterator

import pymupdf
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput, NotFound
from payproof.domain.classification import DocKind
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent, Customer, UploadSession, UploadSessionFile
from payproof.services import intake, intake_classify
from payproof.services.intake import Incoming
from tests.integration.factories import Tenant, add, package
from tests.integration.test_upload_service import FakeStorage
from tests.pdf_samples import JS, pdf

PNG = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + b"\0" * 17 + b"\0\0\0\0IEND\xaeB`\x82"


def text_pdf(*lines: str) -> bytes:
    doc = pymupdf.open()  # type: ignore[no-untyped-call]
    page = doc.new_page()
    page.insert_text((72, 72), "\n".join(lines))
    return bytes(doc.tobytes())  # type: ignore[no-untyped-call]


async def _each(files: tuple[Incoming, ...]) -> AsyncIterator[Incoming]:
    for f in files:
        yield f


async def upload_files(
    db: AsyncSession, storage: FakeStorage, t: Tenant, *files: tuple[str, bytes]
) -> tuple[UploadSession, list[UploadSessionFile]]:
    bind_tenant(db, t.company.id)
    s = await intake.create(db, user_id=t.user.id)
    incoming = tuple(Incoming(name, None, data) for name, data in files)
    locked = await intake.owned(db, s.id, t.user.id, lock=True)
    rows = await intake.add_files(db, storage, locked, _each(incoming), len(incoming))
    return locked, rows


async def test_clean_files_are_classified_with_their_evidence(
    db: AsyncSession, a: Tenant, caplog: pytest.LogCaptureFixture
) -> None:
    storage = FakeStorage()
    words = "Qizil Qum 1402375611"  # customer name + VÖEN in the text, never logged
    s, _ = await upload_files(
        db, storage, a,
        ("INV-77.pdf", text_pdf("HESAB-FAKTURA", f"Alici: {words}", "PO-123")),
        ("TS-9.png", PNG),
        ("scan.pdf", text_pdf("Salam")),
        ("bad.pdf", pdf(1, JS)),
    )  # fmt: skip
    with caplog.at_level(logging.DEBUG):
        out = await intake_classify.classify_session(db, storage, s)
    got = {r.file_name: (r.kind, r.kind_source) for r in out}
    assert got == {
        "INV-77.pdf": ("INVOICE", "FILE_NAME"),
        "TS-9.png": ("DELIVERY_NOTE", "FILE_NAME"),
        "scan.pdf": ("UNKNOWN", None),  # no signal: never guessed
        "bad.pdf": (None, None),  # quarantined: never classified
    }
    inv = next(r for r in out if r.file_name == "INV-77.pdf")
    assert inv.facts is not None and inv.facts["po_number"] == "PO-123"
    assert inv.facts["customers"] == [{"customer_id": str(a.customer.id), "reason": "VOEN"}]
    assert "1402375611" not in caplog.text and "HESAB" not in caplog.text


async def test_the_mock_provider_only_suggests(db: AsyncSession, a: Tenant) -> None:
    c2 = Customer(company_id=a.company.id, name="C", external_id="CRQ", voen="1305884421")
    await add(db, c2)
    storage = FakeStorage()
    s, _ = await upload_files(db, storage, a, ("INV-1051.pdf", text_pdf("Sened")))
    [row] = await intake_classify.classify_session(db, storage, s)
    assert (row.kind, row.suggested_kind) == ("INVOICE", "INVOICE")
    assert row.facts is not None and row.facts["hint"]["set"] == "n1"
    assert row.facts["customers"] == [{"customer_id": str(c2.id), "reason": "AI_SUGGESTION"}]


async def test_another_tenants_customer_is_never_proposed(
    db: AsyncSession, a: Tenant, b: Tenant
) -> None:
    storage = FakeStorage()  # b's customer has the same VÖEN: invisible to a's session
    s, _ = await upload_files(db, storage, a, ("INV-1.pdf", text_pdf("FAKTURA 1402375611")))
    [row] = await intake_classify.classify_session(db, storage, s)
    assert row.facts is not None
    assert {h["customer_id"] for h in row.facts["customers"]} == {str(a.customer.id)}


async def test_a_person_sets_the_kind_and_it_is_audited(db: AsyncSession, a: Tenant) -> None:
    storage = FakeStorage()
    s, (scan, bad) = await upload_files(
        db, storage, a, ("scan.pdf", text_pdf("x")), ("bad.pdf", pdf(1, JS))
    )
    await intake_classify.classify_session(db, storage, s)
    await _order(db, a, s, scan)
    await db.refresh(scan)
    assert (scan.kind, scan.kind_source) == ("ORDER", "MANUAL")
    again = await intake_classify.classify_session(db, storage, s)  # a manual kind is kept
    assert next(r for r in again if r.id == scan.id).kind == "ORDER"
    event = await db.scalar(select(AuditEvent).where(AuditEvent.object_id == scan.id))
    assert event is not None and event.action == "intake.kind_set"
    with pytest.raises(InvalidInput):
        await _order(db, a, s, bad)


async def _order(db: AsyncSession, a: Tenant, s: UploadSession, f: UploadSessionFile) -> None:
    await intake_classify.set_kind(
        db, actor_id=a.user.id, upload=s, file_id=f.id, kind=DocKind.ORDER
    )


async def test_a_confirmed_or_foreign_file_cannot_be_retyped(db: AsyncSession, a: Tenant) -> None:
    storage = FakeStorage()
    _, (foreign,) = await upload_files(db, storage, a, ("INV-6.pdf", text_pdf("x")))
    s, (inv,) = await upload_files(db, storage, a, ("INV-5.pdf", text_pdf("x")))
    await intake_classify.classify_session(db, storage, s)
    pkg = package(a, "INV-5")
    await add(db, pkg)
    inv.package_id = pkg.id
    await db.flush()
    with pytest.raises(Conflict):
        await _order(db, a, s, inv)
    with pytest.raises(NotFound):  # a file of another session (another tenant: tests/api)
        await _order(db, a, s, foreign)
