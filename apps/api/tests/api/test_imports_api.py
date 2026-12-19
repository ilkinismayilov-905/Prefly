"""Bulk import over HTTP (B-40a): batches as in the contract, counters from the items, an unsafe
ZIP refused as a whole, nothing visible across companies."""

from collections.abc import Callable

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.auth import issue_dev_token
from payproof.core.settings import get_settings
from payproof.seed.fixtures import uid
from tests.api.test_contract import assert_matches
from tests.integration.factories import make_tenant
from tests.integration.test_intake_classify import text_pdf
from tests.services.test_intake_archive import make_zip

Auth = Callable[[str], dict[str, str]]
PDF = "application/pdf"


def _form() -> dict[str, str]:
    return {"customer_id": str(uid("c2")), "owner_id": str(uid("u1"))}


async def test_create_read_and_list_a_batch(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    archive = make_zip(("a/invoice-b40-1.pdf", text_pdf("FAKTURA", "B40-1")), ("x.csv", b"a,b\n"))
    evil = make_zip(("../../invoice-b40-2.pdf", text_pdf("FAKTURA")))
    files = [
        ("files", ("invoice-b40-3.pdf", text_pdf("FAKTURA", "B40-3"), PDF)),
        ("files", ("march.zip", archive, "application/zip")),
        ("files", ("evil.zip", evil, "application/zip")),
    ]
    r = await client.post("/v1/import-batches", headers=auth("u1"), data=_form(), files=files)
    assert r.status_code == 201, r.text
    body = r.json()
    assert_matches("ImportBatch", body)
    got = [(i["file_name"], i["archive_name"], i["status"], i["reason"]) for i in body["items"]]
    assert got == [
        ("invoice-b40-3.pdf", None, "QUEUED", None),
        ("invoice-b40-1.pdf", "march.zip", "QUEUED", None),
        ("x.csv", "march.zip", "QUEUED", None),
        ("evil.zip", None, "FAILED", "PATH_TRAVERSAL"),
    ]
    batch = body["batch"]
    assert (batch["state"], body["upload_session_id"]) == ("PROCESSING", None)
    assert batch["progress"] == {
        "total": 4, "queued": 3, "processing": 0, "ready": 0, "duplicate": 0,
        "needs_review": 0, "failed": 1, "cancelled": 0, "done": 1,
    }  # fmt: skip
    one = await client.get(f"/v1/import-batches/{batch['id']}", headers=auth("u2"))
    assert one.status_code == 200 and one.json() == body  # a colleague editor sees it
    listed = await client.get("/v1/import-batches?limit=1", headers=auth("u1"))
    assert listed.status_code == 200, listed.text
    assert_matches("ImportBatchList", listed.json())
    assert listed.json()["items"] == [batch]


async def test_no_batch_crosses_companies_and_limits_hold(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    files = [("files", ("invoice-b40-4.pdf", text_pdf("FAKTURA"), PDF))]
    r = await client.post("/v1/import-batches", headers=auth("u1"), data=_form(), files=files)
    batch_id = r.json()["batch"]["id"]
    other = await make_tenant(seeded)
    token, _ = issue_dev_token(other.user.id, get_settings().jwt_secret.get_secret_value())
    stranger = {"Authorization": f"Bearer {token}"}
    assert (await client.get(f"/v1/import-batches/{batch_id}", headers=stranger)).status_code == 404
    assert (await client.get("/v1/import-batches", headers=stranger)).json()["items"] == []
    foreign = {"customer_id": str(other.customer.id), "owner_id": str(uid("u1"))}
    r = await client.post("/v1/import-batches", headers=auth("u1"), data=foreign, files=files)
    assert r.status_code == 404  # another company's customer
    many = [("files", (f"invoice-{n}.pdf", b"%PDF-", PDF)) for n in range(21)]
    r = await client.post("/v1/import-batches", headers=auth("u1"), data=_form(), files=many)
    assert r.status_code == 422 and r.json()["error"]["details"] == {"max_files": 20}


async def test_a_batch_from_an_upload_session(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    sid = (await client.post("/v1/upload-sessions", headers=auth("u1"))).json()["id"]
    files = [("files", ("invoice-b40-5.pdf", text_pdf("FAKTURA", "B40-5"), PDF))]
    await client.post(f"/v1/upload-sessions/{sid}/files", headers=auth("u1"), files=files)
    url = f"/v1/upload-sessions/{sid}/import-batches"
    r = await client.post(url, headers=auth("u1"), json=_form())
    assert r.status_code == 201, r.text
    assert_matches("ImportBatch", r.json())
    assert (r.json()["batch"]["source"], r.json()["upload_session_id"]) == ("SESSION", sid)
    assert [i["status"] for i in r.json()["items"]] == ["QUEUED"]
    other = await client.post(url, headers=auth("u2"), json=_form())
    assert other.status_code == 404  # another member's session
