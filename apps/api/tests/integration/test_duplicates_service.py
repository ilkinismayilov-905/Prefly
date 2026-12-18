"""B-35b: duplicate matches of a live package — same company and customer only, soft-deleted
ignored, hard (same file / same number) never dismissible."""

import datetime as dt
import hashlib
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import InvalidInput, NotFound
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    AuditEvent,
    Customer,
    Document,
    DuplicateDismissal,
    ExtractedInvoice,
    InvoicePackage,
)
from payproof.services import duplicates, package_create
from payproof.services.duplicates import DuplicateInvoice, dismiss, matches_for, review
from payproof.services.upload import Upload, upload
from tests.integration.factories import Tenant, add, make_tenant, package, version
from tests.integration.test_upload_service import PDF, FakeStorage


async def _pkg(
    db: AsyncSession,
    t: Tenant,
    number: str | None,
    sha: str,
    *,
    total: str | None = None,
    customer: Customer | None = None,
    **over: object,
) -> InvoicePackage:
    pkg = package(t, number, **over)  # type: ignore[arg-type]
    if customer is not None:
        pkg.customer_id = customer.id
    await add(db, pkg)
    doc = Document(company_id=t.company.id, package_id=pkg.id, type="invoice")
    await add(db, doc)
    v = version(doc, t, sha256=sha, storage_key=f"{pkg.id}/{uuid.uuid4()}")
    await add(db, v)
    if total is not None:
        inv = ExtractedInvoice(
            company_id=t.company.id, document_version_id=v.id, total=Decimal(total), currency="AZN"
        )
        await add(db, inv)
    return pkg


def _sha(c: str) -> str:
    return c * 64


@pytest.fixture
async def foreign(db: AsyncSession) -> InvoicePackage:
    """Another company's package with the same number and file as the tests' first one."""
    return await _pkg(db, await make_tenant(db), "INV-1", _sha("a"))


@pytest.fixture
async def t(db: AsyncSession, foreign: InvoicePackage) -> Tenant:
    tenant = await make_tenant(db)
    bind_tenant(db, tenant.company.id)  # after every foreign row: writes cannot cross tenants
    return tenant


async def test_same_file_in_another_package_is_a_hard_match(db: AsyncSession, t: Tenant) -> None:
    old = await _pkg(db, t, "INV-1", _sha("a"))
    new = await _pkg(db, t, "INV-2", _sha("a"))
    [m] = await matches_for(db, new.id)
    assert m["package_id"] == str(old.id) and m["invoice_number"] == "INV-1"
    assert (m["hard"], m["reasons"], m["version_no"]) == (True, ["SAME_FILE"], 1)
    assert isinstance(m["status"], str)


async def test_number_written_differently_is_a_hard_match(db: AsyncSession, t: Tenant) -> None:
    old = await _pkg(db, t, "INV-001", _sha("a"))
    # both live with the same normalised number cannot exist (unique index): the second one is
    # the package being checked, whose raw number we compare without storing its key
    new = await _pkg(db, t, "INV-777", _sha("b"))
    new.invoice_number = "inv 001"
    [m] = await matches_for(db, new.id)
    assert m["package_id"] == str(old.id) and m["hard"] is True
    assert m["reasons"] == ["SAME_NUMBER_AND_CUSTOMER", "SAME_NUMBER_FORMAT_ONLY"]


async def test_other_company_deleted_and_other_customer_are_never_matched(
    db: AsyncSession, t: Tenant, foreign: InvoicePackage
) -> None:
    # `foreign`: other company, same file + number
    await _pkg(db, t, "INV-1", _sha("a"), deleted_at=dt.datetime.now(dt.UTC))
    second = Customer(company_id=t.company.id, name="Başqa", external_id="C-X", voen="1402375612")
    await add(db, second)
    await _pkg(db, t, "INV-9", _sha("a"), customer=second)  # same file, another customer
    new = await _pkg(db, t, "INV-1", _sha("a"))
    assert await matches_for(db, new.id) == []
    with pytest.raises(NotFound):  # another company's package is not even found
        await matches_for(db, foreign.id)


async def test_new_version_of_the_same_package_is_not_a_conflict(
    db: AsyncSession, t: Tenant
) -> None:
    pkg = await _pkg(db, t, "INV-1", _sha("a"))
    doc = await db.scalar(select(Document).where(Document.package_id == pkg.id))
    assert doc is not None
    await add(db, version(doc, t, 2, sha256=_sha("b"), storage_key=f"{pkg.id}/v2"))
    assert await matches_for(db, pkg.id) == []


async def _similar(
    db: AsyncSession, t: Tenant, monkeypatch: pytest.MonkeyPatch
) -> tuple[InvoicePackage, InvoicePackage]:
    # VÖENs are not extracted yet (always None in production): inject them to reach the rule
    monkeypatch.setattr(duplicates, "_parties", lambda _: ("1402375611", "1700000001"))
    old = await _pkg(db, t, "INV-1", _sha("a"), total="100.00")
    new = await _pkg(db, t, "INV-2", _sha("b"), total="100.004")
    return old, new


async def test_soft_similarity_is_listed_and_dismissible_idempotently(
    db: AsyncSession, t: Tenant, monkeypatch: pytest.MonkeyPatch
) -> None:
    old, new = await _similar(db, t, monkeypatch)
    [m] = (await review(db, new.id))["matches"]
    assert (m["package_id"], m["hard"]) == (str(old.id), False)
    assert m["reasons"] == ["SAME_PARTIES", "SAME_AMOUNT_AND_DATE"]

    reason = "Fərqli xidmət dövrü üçündür"
    out = await dismiss(db, actor_id=t.user.id, package_id=new.id, reason=reason)
    assert out["dismissal"]["reason"] == reason and out["dismissal"]["by"]["id"] == t.user.id
    audits = select(AuditEvent).where(AuditEvent.action == "package.duplicate_dismissed")
    assert len((await db.scalars(audits)).all()) == 1
    await dismiss(db, actor_id=t.user.id, package_id=new.id, reason=reason)  # same: no event
    assert len((await db.scalars(audits)).all()) == 1
    await dismiss(db, actor_id=t.user.id, package_id=new.id, reason="Başqa əsaslandırma var")
    assert len((await db.scalars(audits)).all()) == 2
    rows = (await db.scalars(select(DuplicateDismissal))).all()
    assert [r.reason for r in rows] == ["Başqa əsaslandırma var"]


async def test_hard_match_cannot_be_dismissed(db: AsyncSession, t: Tenant) -> None:
    await _pkg(db, t, "INV-1", _sha("a"))
    new = await _pkg(db, t, "INV-2", _sha("a"))
    with pytest.raises(DuplicateInvoice) as err:
        await dismiss(db, actor_id=t.user.id, package_id=new.id, reason="Bu fərqli fakturadır")
    assert err.value.details["matches"][0]["hard"] is True
    assert (await db.scalars(select(DuplicateDismissal))).all() == []


async def test_duplicate_file_refusal_links_the_matching_package(
    db: AsyncSession, t: Tenant
) -> None:
    sha = hashlib.sha256(PDF).hexdigest()
    old = await _pkg(db, t, "INV-1", sha)
    new = await _pkg(db, t, "INV-2", sha)
    storage = FakeStorage()
    out = await upload(
        db, storage, actor_id=t.user.id, package_id=new.id, doc_type="invoice",
        up=Upload("a.pdf", PDF, 1), endpoint="uploadDocument", key=uuid.uuid4(),
    )  # fmt: skip
    details = out.body["error"]["details"]
    assert (out.status_code, out.body["error"]["code"]) == (409, "DUPLICATE_FILE")
    assert details["version_no"] == 1 and storage.puts == []
    assert [(m["package_id"], m["hard"]) for m in details["matches"]] == [(str(old.id), True)]


async def test_short_reason_is_refused(db: AsyncSession, t: Tenant) -> None:
    new = await _pkg(db, t, "INV-2", _sha("a"))
    with pytest.raises(InvalidInput):
        await dismiss(db, actor_id=t.user.id, package_id=new.id, reason="   qısa    ")


def demo_numbers(monkeypatch: pytest.MonkeyPatch, by_file: dict[str, str]) -> None:
    """Pretend the given invoice files are demo sets with these (raw) invoice numbers."""
    monkeypatch.setattr(
        package_create,
        "newset_for",
        lambda name: (
            {"invoice_number": by_file[name], "currency": "AZN", "invoice_date": "2026-11-03"}
            if name in by_file
            else None
        ),
    )
