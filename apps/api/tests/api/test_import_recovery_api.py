"""Import recovery over HTTP (B-40b): cancel, retry and the error report as in the contract; the
CSV never carries a formula; package editors only; nothing across companies."""

from collections.abc import Callable

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.auth import issue_dev_token
from payproof.core.settings import get_settings
from payproof.seed.fixtures import uid
from tests.api.test_contract import assert_matches
from tests.integration.factories import make_tenant
from tests.integration.test_intake_classify import text_pdf

Auth = Callable[[str], dict[str, str]]
PDF = "application/pdf"


async def _batch(client: httpx.AsyncClient, auth: Auth) -> dict[str, object]:
    form = {"customer_id": str(uid("c2")), "owner_id": str(uid("u1"))}
    files = [
        ("files", ("invoice-b40b-1.pdf", text_pdf("FAKTURA", "B40B-1"), PDF)),
        ("files", ("=HYPERLINK(1).exe", b"MZ\0\0" + b"\0" * 60, "application/octet-stream")),
    ]
    r = await client.post("/v1/import-batches", headers=auth("u1"), data=form, files=files)
    assert r.status_code == 201, r.text
    body: dict[str, object] = r.json()
    return body


async def test_cancel_retry_and_the_error_report(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    created = await _batch(client, auth)
    batch_id = created["batch"]["id"]  # type: ignore[index]
    base = f"/v1/import-batches/{batch_id}"

    r = await client.post(f"{base}/cancel-unstarted", headers=auth("u1"))
    assert r.status_code == 200, r.text
    assert_matches("ImportBatch", r.json())
    assert [i["status"] for i in r.json()["items"]] == ["CANCELLED", "FAILED"]
    again = await client.post(f"{base}/cancel-unstarted", headers=auth("u2"))
    assert again.json() == r.json()  # idempotent
    retried = await client.post(f"{base}/retry-failed", headers=auth("u1"))
    assert retried.status_code == 200 and retried.json() == r.json()  # a refused file stays

    report = await client.get(f"{base}/error-report", headers=auth("u1"))
    assert report.status_code == 200, report.text
    body = report.json()
    assert_matches("ImportErrorReport", body)
    keys = ("position", "status", "reason", "kind", "retriable")
    assert [tuple(x[k] for k in keys) for x in body["items"]] == [
        (0, "CANCELLED", None, "CANCELLED", False),
        (1, "FAILED", "EXECUTABLE", "FILE_REFUSED", False),
    ]
    kinds = [{"kind": "CANCELLED", "count": 1}, {"kind": "FILE_REFUSED", "count": 1}]
    assert body["by_kind"] == kinds
    assert (body["retriable"], body["progress"]["cancelled"]) == (0, 1)
    en = await client.get(f"{base}/error-report", headers=auth("u1") | {"Accept-Language": "en"})
    assert en.json()["items"][0]["message"] == "Cancelled before processing."

    csv = await client.get(f"{base}/error-report?format=csv", headers=auth("u1"))
    assert csv.status_code == 200 and csv.headers["content-type"].startswith("text/csv")
    assert "attachment" in csv.headers["content-disposition"]
    lines = csv.text.split("\r\n")
    header = "position,file_name,archive_name,status,reason,kind,message,attempts,retriable"
    assert lines[0] == "\ufeff" + header
    name = body["items"][1]["file_name"]
    assert name.startswith("=")  # the client's name as given...
    assert f'"\'{name}"' in lines[2] and f'"{name}"' not in lines[2]  # ...never a formula
    assert lines[1].startswith('"0","invoice-b40b-1.pdf","","CANCELLED","","CANCELLED"')
    bad = await client.get(f"{base}/error-report?format=xml", headers=auth("u1"))
    assert bad.status_code == 400


async def test_only_editors_of_the_company_reach_it(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    created = await _batch(client, auth)
    base = f"/v1/import-batches/{created['batch']['id']}"  # type: ignore[index]
    other = await make_tenant(seeded)
    token, _ = issue_dev_token(other.user.id, get_settings().jwt_secret.get_secret_value())
    stranger = {"Authorization": f"Bearer {token}"}
    for method, path in (
        ("POST", "/retry-failed"), ("POST", "/cancel-unstarted"), ("GET", "/error-report"),
        ("GET", "/error-report?format=csv"),
    ):  # fmt: skip
        auditor = await client.request(method, base + path, headers=auth("u5"))
        assert auditor.status_code == 403, (path, auditor.text)
        assert (await client.request(method, base + path, headers=stranger)).status_code == 404
    still = await client.get(base, headers=auth("u1"))
    assert [i["status"] for i in still.json()["items"]] == ["QUEUED", "FAILED"]  # untouched
