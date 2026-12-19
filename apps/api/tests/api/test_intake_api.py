"""Smart Upload intake over HTTP (B-39a): editors only, the caller's own session only, every
file answered with a scan state, responses as in the contract."""

import datetime as dt
import uuid
from collections.abc import Callable

import httpx
import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.auth import issue_dev_token
from payproof.core.settings import get_settings
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Job, UploadSession, UploadSessionFile
from payproof.seed.identity import COMPANY_ID
from payproof.services.intake import PURGE_JOB
from payproof.storage.s3 import get_storage
from tests.api.test_contract import assert_matches
from tests.integration.factories import make_tenant
from tests.pdf_samples import LOCKED, pdf

Auth = Callable[[str], dict[str, str]]


def _pdf() -> bytes:
    return pdf()


def _locked_pdf() -> bytes:
    return pdf(**LOCKED)


async def _session(client: httpx.AsyncClient, headers: dict[str, str]) -> str:
    r = await client.post("/v1/upload-sessions", headers=headers)
    assert r.status_code == 201, r.text
    assert_matches("UploadSession", r.json())
    return str(r.json()["id"])


async def test_files_get_a_scan_state_and_only_clean_ones_are_stored(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    sid, pdf = await _session(client, auth("u1")), _pdf()
    files = [
        ("files", ("../../etc/INV-1.pdf", pdf, "application/pdf")),
        ("files", ("şifrəli.pdf", _locked_pdf(), "application/pdf")),
        ("files", ("paket.zip", b"PK\x05\x06" + b"\0" * 18, "application/zip")),
        ("files", ("proqram.exe", b"MZ\x90\x00" + b"\0" * 60, "application/octet-stream")),
    ]
    r = await client.post(f"/v1/upload-sessions/{sid}/files", headers=auth("u1"), files=files)
    assert r.status_code == 201, r.text
    assert_matches("UploadSessionFileList", r.json())
    got = [(f["file_name"], f["status"], f["reason"]) for f in r.json()["items"]]
    assert got == [
        ("INV-1.pdf", "CLEAN", None),
        ("şifrəli.pdf", "QUARANTINED", "ENCRYPTED"),
        ("paket.zip", "REJECTED", "ARCHIVE_NOT_SUPPORTED"),
        ("proqram.exe", "QUARANTINED", "EXECUTABLE"),
    ]
    bind_tenant(seeded, COMPANY_ID)
    rows = (
        await seeded.scalars(select(UploadSessionFile).order_by(UploadSessionFile.created_at))
    ).all()
    assert [r.storage_key is not None for r in rows] == [True, False, False, False]
    assert await get_storage().get(rows[0].storage_key or "") == pdf

    listed = await client.get(f"/v1/upload-sessions/{sid}/files", headers=auth("u1"))
    assert listed.json() == r.json()
    assert_matches("UploadSessionFileList", listed.json())

    clean = r.json()["items"][0]["id"]
    gone = await client.delete(f"/v1/upload-sessions/{sid}/files/{clean}", headers=auth("u1"))
    assert gone.status_code == 204
    again = await client.delete(f"/v1/upload-sessions/{sid}/files/{clean}", headers=auth("u1"))
    assert again.status_code == 404


async def test_the_auditor_cannot_use_intake(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    r = await client.post("/v1/upload-sessions", headers=auth("u5"))
    assert r.status_code == 403
    assert_matches("Error", r.json())


@pytest.mark.parametrize("who", ["approver", "other_company"])
async def test_someone_elses_session_is_not_found(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth, who: str
) -> None:
    sid = await _session(client, auth("u1"))
    if who == "approver":
        headers = auth("u2")  # same company, another member
    else:
        t = await make_tenant(seeded)
        token, _ = issue_dev_token(t.user.id, get_settings().jwt_secret.get_secret_value())
        headers = {"Authorization": f"Bearer {token}"}
    files = [("files", ("a.pdf", _pdf(), "application/pdf"))]
    for r in [
        await client.get(f"/v1/upload-sessions/{sid}/files", headers=headers),
        await client.post(f"/v1/upload-sessions/{sid}/files", headers=headers, files=files),
        await client.delete(f"/v1/upload-sessions/{sid}/files/{uuid.uuid4()}", headers=headers),
    ]:
        assert r.status_code == 404, r.text
        assert r.json()["error"]["details"] == {}  # nothing about the session leaks


async def test_an_expired_session_is_closed(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    sid = await _session(client, auth("u1"))
    past = dt.datetime.now(dt.UTC) - dt.timedelta(seconds=1)
    bind_tenant(seeded, COMPANY_ID)
    await seeded.execute(
        update(UploadSession).where(UploadSession.id == uuid.UUID(sid)).values(expires_at=past)
    )
    files = [("files", ("a.pdf", _pdf(), "application/pdf"))]
    r = await client.post(f"/v1/upload-sessions/{sid}/files", headers=auth("u1"), files=files)
    assert r.status_code == 404
    assert r.json()["error"]["details"] == {"reason": "SESSION_EXPIRED"}
    assert_matches("Error", r.json())


async def test_too_many_files_in_one_request(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    sid = await _session(client, auth("u1"))
    files = [("files", (f"{i}.pdf", b"x", "application/pdf")) for i in range(21)]
    r = await client.post(f"/v1/upload-sessions/{sid}/files", headers=auth("u1"), files=files)
    assert r.status_code == 422
    assert r.json()["error"]["details"] == {"max_files": 20}


async def test_the_cleanup_job_is_internal(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    await _session(client, auth("u1"))
    job = await seeded.scalar(select(Job).where(Job.kind == PURGE_JOB))
    assert job is not None
    assert (await client.get(f"/v1/jobs/{job.id}", headers=auth("u1"))).status_code == 404
