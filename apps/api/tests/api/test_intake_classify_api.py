"""Smart Upload classification and grouping over HTTP (B-39b): proposals as in the contract,
a confirmed group becomes exactly one package, nothing crosses members or companies."""

import uuid
from collections.abc import Callable

import httpx
import pymupdf
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.auth import issue_dev_token
from payproof.core.settings import get_settings
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import InvoicePackage
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from tests.api.test_contract import assert_matches
from tests.integration.factories import make_tenant
from tests.integration.test_intake_classify import text_pdf

Auth = Callable[[str], dict[str, str]]


def _jpg() -> bytes:
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 4), False)  # type: ignore[no-untyped-call]
    pix.clear_with(255)  # type: ignore[no-untyped-call]
    return bytes(pix.tobytes("jpg"))  # type: ignore[no-untyped-call]


async def _demo_session(
    client: httpx.AsyncClient, headers: dict[str, str]
) -> tuple[str, dict[str, str]]:
    """The demo set n1 (fixtures/newsets.json) plus a file without any signal."""
    sid = (await client.post("/v1/upload-sessions", headers=headers)).json()["id"]
    files = [
        ("files", ("INV-1051.pdf", text_pdf("HESAB-FAKTURA", "PO-399"), "application/pdf")),
        ("files", ("PO-399.pdf", text_pdf("SIFARIS"), "application/pdf")),
        ("files", ("TS-5547.jpg", _jpg(), "image/jpeg")),
        ("files", ("scan.pdf", text_pdf("salam"), "application/pdf")),
    ]
    r = await client.post(f"/v1/upload-sessions/{sid}/files", headers=headers, files=files)
    assert r.status_code == 201, r.text
    ids = {f["file_name"]: f["id"] for f in r.json()["items"]}
    return sid, ids


async def _count(db: AsyncSession) -> int:
    bind_tenant(db, COMPANY_ID)
    return await db.scalar(select(func.count()).select_from(InvoicePackage)) or 0


async def test_classify_propose_and_confirm_once(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    sid, ids = await _demo_session(client, auth("u1"))
    r = await client.post(f"/v1/upload-sessions/{sid}/classify", headers=auth("u1"))
    assert r.status_code == 200, r.text
    assert_matches("UploadProposal", r.json())
    kinds = {f["file_name"]: (f["kind"], f["confidence"]) for f in r.json()["files"]}
    assert kinds["TS-5547.jpg"] == ("DELIVERY_NOTE", None)
    assert kinds["scan.pdf"] == ("UNKNOWN", None)
    [g] = r.json()["groups"]
    assert g["customer_id"] == str(uid("c2")) and g["rule_set_version"] == 1
    assert {(li["kind"], li["reason"]) for li in g["links"]} == {
        ("ORDER", "PO_NUMBER"),
        ("DELIVERY_NOTE", "AI_SUGGESTION"),
    }
    assert g["missing"] == [{"item": "RESPONSIBLE", "stage": "CREATE"}]
    assert r.json()["unassigned"] == [{"file_id": ids["scan.pdf"], "reason": "UNKNOWN_KIND"}]
    proposal = await client.get(f"/v1/upload-sessions/{sid}/proposal", headers=auth("u1"))
    assert proposal.json() == r.json()

    before = await _count(seeded)
    body = {
        "invoice_file_id": ids["INV-1051.pdf"], "customer_id": str(uid("c2")),
        "owner_id": str(uid("u1")), "order_file_id": ids["PO-399.pdf"],
        "delivery_file_id": ids["TS-5547.jpg"],
    }  # fmt: skip
    url = f"/v1/upload-sessions/{sid}/groups"
    first = await client.post(url, headers=auth("u1"), json=body)
    assert first.status_code == 202, first.text
    assert_matches("JobAccepted", first.json())
    again = await client.post(url, headers=auth("u1"), json=body)
    assert (again.status_code, again.json()) == (202, first.json())
    assert await _count(seeded) == before + 1
    changed = await client.post(url, headers=auth("u1"), json={**body, "owner_id": str(uid("u2"))})
    assert changed.status_code == 409
    assert changed.json()["error"]["details"]["reason"] == "ALREADY_CONFIRMED"
    retype = await client.put(
        f"{url[: -len('/groups')]}/files/{ids['PO-399.pdf']}/kind",
        headers=auth("u1"), json={"kind": "ATTACHMENT"},
    )  # fmt: skip
    assert retype.status_code == 409
    assert await _count(seeded) == before + 1


async def test_a_person_types_an_unknown_file(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    sid, ids = await _demo_session(client, auth("u1"))
    await client.post(f"/v1/upload-sessions/{sid}/classify", headers=auth("u1"))
    url = f"/v1/upload-sessions/{sid}/files/{ids['scan.pdf']}/kind"
    r = await client.put(url, headers=auth("u1"), json={"kind": "ATTACHMENT"})
    assert r.status_code == 200, r.text
    assert_matches("UploadProposal", r.json())
    assert {"file_id": ids["scan.pdf"], "reason": "ATTACHMENT"} in r.json()["unassigned"]
    bad = await client.put(url, headers=auth("u1"), json={"kind": "PAID"})
    assert bad.status_code == 400  # not a kind (request schema)


async def test_no_session_file_or_customer_crosses_tenants(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    sid, ids = await _demo_session(client, auth("u1"))
    other = await make_tenant(seeded)
    token, _ = issue_dev_token(other.user.id, get_settings().jwt_secret.get_secret_value())
    stranger = {"Authorization": f"Bearer {token}"}
    for headers in (stranger, auth("u2")):  # another company; another member
        assert (
            await client.get(f"/v1/upload-sessions/{sid}/proposal", headers=headers)
        ).status_code == 404
    body = {
        "invoice_file_id": ids["INV-1051.pdf"], "customer_id": str(other.customer.id),
        "owner_id": str(uid("u1")),
    }  # fmt: skip
    await client.post(f"/v1/upload-sessions/{sid}/classify", headers=auth("u1"))
    before = await _count(seeded)
    r = await client.post(f"/v1/upload-sessions/{sid}/groups", headers=auth("u1"), json=body)
    assert r.status_code == 404, r.text  # another company's customer is not found
    missing_owner = {k: v for k, v in body.items() if k != "owner_id"}
    r = await client.post(
        f"/v1/upload-sessions/{sid}/groups", headers=auth("u1"), json=missing_owner
    )
    assert r.status_code == 400  # no package without its responsible (request schema)
    r = await client.post(
        f"/v1/upload-sessions/{sid}/groups", headers=auth("u1"),
        json={**body, "customer_id": str(uid("c2")), "invoice_file_id": str(uuid.uuid4())},
    )  # fmt: skip
    assert r.status_code == 404
    assert await _count(seeded) == before
