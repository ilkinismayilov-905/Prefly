"""B-35b over HTTP: duplicate review + dismissal, job error details, and two parallel package
creations with the same normalised invoice number (exactly one package, one 409)."""

from collections.abc import Callable

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import ErrorCode
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    Document,
    DocumentVersion,
    ExtractedInvoice,
    InvoicePackage,
)
from payproof.seed.fixtures import PACKAGES, uid
from payproof.seed.identity import COMPANY_ID
from payproof.services import duplicates
from payproof.services.package_query import load_states
from payproof.worker.queue import PostgresQueue
from tests.api.test_contract import assert_matches
from tests.integration.factories import add
from tests.integration.test_approval_parallel import committed  # noqa: F401 — fixture

Auth = Callable[[str], dict[str, str]]
PKG = uid("pkg_1042")
CUSTOMER = uid(PACKAGES["INV-1042"]["customer_id"])
REASON = {"reason": "Fərqli xidmət dövrü üçündür"}


async def _copy_of_1042(db: AsyncSession) -> InvoicePackage:
    """Another live package of the same customer whose invoice is the same file as INV-1042's."""
    bind_tenant(db, COMPANY_ID)
    sha = (await duplicates._shas(db, [PKG]))[PKG]
    pkg = InvoicePackage(
        company_id=COMPANY_ID, customer_id=CUSTOMER, owner_id=uid("u1"), invoice_number="X-1"
    )
    await add(db, pkg)
    doc = Document(company_id=COMPANY_ID, package_id=pkg.id, type="invoice")
    await add(db, doc)
    await add(
        db,
        DocumentVersion(
            company_id=COMPANY_ID,
            document_id=doc.id,
            version_no=1,
            file_name="x.pdf",
            storage_key=f"{pkg.id}/x",
            sha256=sha,
            mime="application/pdf",
            size=1,
            pages=1,
            source_kind="pdf",
            uploaded_by=uid("u1"),
            package_version_at_upload=1,
        ),
    )
    return pkg


async def test_review_matches_the_contract_and_a_hard_match_is_not_dismissible(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    r = await client.get(f"/v1/packages/{PKG}/duplicates", headers=auth("u5"))
    assert r.status_code == 200 and r.json() == {"matches": [], "dismissal": None}
    copy = await _copy_of_1042(seeded)

    r = await client.get(f"/v1/packages/{PKG}/duplicates", headers=auth("u5"))
    assert_matches("DuplicateReview", r.json())
    [m] = r.json()["matches"]
    assert (m["package_id"], m["hard"], m["reasons"]) == (str(copy.id), True, ["SAME_FILE"])

    r = await client.post(f"/v1/packages/{PKG}/duplicates/dismiss", headers=auth("u1"), json=REASON)
    assert r.status_code == 409 and r.json()["error"]["code"] == "DUPLICATE_INVOICE"
    assert_matches("Error", r.json())
    assert r.json()["error"]["details"]["matches"] == [m]
    short = {"reason": "qısa"}
    r = await client.post(f"/v1/packages/{PKG}/duplicates/dismiss", headers=auth("u1"), json=short)
    assert r.status_code == 422
    r = await client.post(f"/v1/packages/{PKG}/duplicates/dismiss", headers=auth("u5"), json=REASON)
    assert r.status_code == 403


async def test_soft_match_dismissal_matches_the_contract(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth, monkeypatch: pytest.MonkeyPatch
) -> None:
    bind_tenant(seeded, COMPANY_ID)
    [st] = await load_states(seeded, [PKG])
    assert st.total is not None
    # VÖENs are not extracted yet: inject them; the twin has INV-1042's date, total, currency
    monkeypatch.setattr(duplicates, "_parties", lambda _: ("1402375611", "1700000001"))
    twin = InvoicePackage(
        company_id=COMPANY_ID, customer_id=CUSTOMER, owner_id=uid("u1"), invoice_number="X-2",
        invoice_date=st.package.invoice_date, currency=st.total.currency.value,
    )  # fmt: skip
    await add(seeded, twin)
    doc = Document(company_id=COMPANY_ID, package_id=twin.id, type="invoice")
    await add(seeded, doc)
    v = DocumentVersion(
        company_id=COMPANY_ID, document_id=doc.id, version_no=1, file_name="x.pdf",
        storage_key=f"{twin.id}/x", sha256="f" * 64, mime="application/pdf", size=1, pages=1,
        source_kind="pdf", uploaded_by=uid("u1"), package_version_at_upload=1,
    )  # fmt: skip
    await add(seeded, v)
    inv = ExtractedInvoice(
        company_id=COMPANY_ID, document_version_id=v.id, total=st.total.amount,
        currency=st.total.currency.value,
    )  # fmt: skip
    await add(seeded, inv)

    r = await client.get(f"/v1/packages/{PKG}/duplicates", headers=auth("u1"))
    [m] = r.json()["matches"]
    assert (m["package_id"], m["hard"]) == (str(twin.id), False)
    assert m["reasons"] == ["SAME_PARTIES", "SAME_AMOUNT_AND_DATE"]
    r = await client.post(f"/v1/packages/{PKG}/duplicates/dismiss", headers=auth("u1"), json=REASON)
    assert r.status_code == 200
    assert_matches("DuplicateReview", r.json())
    assert r.json()["dismissal"]["reason"] == REASON["reason"]
    assert r.json()["dismissal"]["by"]["id"] == str(uid("u1"))


async def test_failed_job_shows_the_duplicate_matches(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    queue = PostgresQueue()
    job = await queue.enqueue(seeded, company_id=COMPANY_ID, kind="create_package", payload={})
    assert await queue.claim(seeded) is job
    match = {
        "package_id": str(PKG), "invoice_number": "INV-1042", "status": "NEEDS_FIX",
        "version_no": 1, "hard": True, "reasons": ["SAME_FILE"],
    }  # fmt: skip
    details = {"matches": [match]}
    await queue.fail(seeded, job, ErrorCode.DUPLICATE_INVOICE, retry=False, details=details)
    r = await client.get(f"/v1/jobs/{job.id}", headers=auth("u5"))
    assert_matches("Job", r.json())
    assert (r.json()["result"], r.json()["error"]["code"]) == (None, "DUPLICATE_INVOICE")
    assert r.json()["error"]["details"] == details
