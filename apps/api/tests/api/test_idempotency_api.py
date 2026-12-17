"""`Idempotency-Key` (B-31b): scoped to company + user + endpoint, bound to the request
fingerprint; a replay returns the first status and body with no new audit, event or job."""

import uuid
from collections.abc import Callable
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent, DocumentVersion, Job, Notification
from payproof.seed.files import placeholder, store_placeholders
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.seed.packages import version_id
from payproof.storage.s3 import get_storage
from tests.api.test_contract import assert_matches

Auth = Callable[[str], dict[str, str]]
PDF = b"%PDF-1.7\n1 0 obj << /Type /Page >> endobj\n%%EOF idem"


async def _counts(db: AsyncSession) -> tuple[int | None, ...]:
    bind_tenant(db, COMPANY_ID)
    models = (AuditEvent, Job, Notification)
    return tuple([await db.scalar(select(func.count()).select_from(m)) for m in models])


def _reused(r: httpx.Response) -> None:
    assert r.status_code == 422, r.text
    assert_matches("Error", r.json())
    assert r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


async def _detail(client: httpx.AsyncClient, auth: Auth, pkg: str) -> dict[str, Any]:
    d: dict[str, Any] = (await client.get(f"/v1/packages/{uid(pkg)}", headers=auth("u1"))).json()
    return d


async def _upload(
    client: httpx.AsyncClient, auth: Auth, user: str, key: str, version: int, name: str
) -> httpx.Response:
    return await client.post(
        f"/v1/packages/{uid('pkg_1035')}/documents",
        headers={**auth(user), "Idempotency-Key": key},
        data={"expected_version": str(version), "type": "delivery"},
        files={"file": (name, PDF, "application/pdf")},
    )


async def test_upload_replay_fingerprint_and_user_scope(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    key, version = str(uuid.uuid4()), (await _detail(client, auth, "pkg_1035"))["version"]
    first = await _upload(client, auth, "u1", key, version, "akt.pdf")
    assert first.status_code == 202, first.text
    before = await _counts(seeded)
    replay = await _upload(client, auth, "u1", key, version, "akt.pdf")
    assert (replay.status_code, replay.json()) == (202, first.json())  # the old version too
    assert await _counts(seeded) == before  # no audit row, no job, no notification
    _reused(await _upload(client, auth, "u1", key, version, "başqa.pdf"))  # other payload
    _reused(await _upload(client, auth, "u7", key, version, "akt.pdf"))  # other user: no replay
    assert await _counts(seeded) == before
    assert (await _detail(client, auth, "pkg_1035"))["version"] == version + 1


async def test_approve_replay_and_reuse(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    d = await _detail(client, auth, "pkg_1038")
    body = {
        "expected_version": d["version"],
        "expected_requirement_set_version": d["requirement_set"]["version"],
        "documents_reviewed": True,
    }
    headers = {**auth("u2"), "Idempotency-Key": str(uuid.uuid4())}
    path = f"/v1/packages/{uid('pkg_1038')}/approve"
    first = await client.post(path, headers=headers, json=body)
    assert first.status_code == 200, first.text
    before = await _counts(seeded)
    again = await client.post(path, headers=headers, json=body)
    assert (again.status_code, again.json()) == (200, first.json())
    _reused(await client.post(path, headers=headers, json={**body, "expected_version": 9}))
    other = f"/v1/packages/{uid('pkg_1042')}/approve"  # same key, same body, other package
    _reused(await client.post(other, headers=headers, json=body))
    assert await _counts(seeded) == before


async def test_export_replay_survives_a_later_version(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    bind_tenant(seeded, COMPANY_ID)
    await store_placeholders(get_storage(), (await seeded.scalars(select(DocumentVersion))).all())
    d = await _detail(client, auth, "pkg_1035")
    body = {
        "expected_version": d["version"],
        "expected_requirement_set_version": d["requirement_set"]["version"],
        "document_version_ids": [str(version_id("pkg_1035", "invoice", 1))],
    }
    headers = {**auth("u1"), "Idempotency-Key": str(uuid.uuid4())}
    path = f"/v1/packages/{uid('pkg_1035')}/export"
    first = await client.post(path, headers=headers, json=body)
    assert first.status_code == 200, first.text
    # a new delivery version moves the package on; the retry still gets the first export
    up = await _upload(client, auth, "u1", str(uuid.uuid4()), d["version"], "akt.pdf")
    assert up.status_code == 202, up.text
    before = await _counts(seeded)
    again = await client.post(path, headers=headers, json=body)
    assert again.status_code == 200, again.text
    assert again.json()["export"] == first.json()["export"]
    assert await _counts(seeded) == before


async def test_create_package_fingerprint_covers_file_names(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    key = str(uuid.uuid4())

    async def create(invoice_name: str) -> httpx.Response:
        return await client.post(
            "/v1/packages",
            headers={**auth("u1"), "Idempotency-Key": key},
            data={"customer_id": str(uid("c1")), "owner_id": str(uid("u1"))},
            files={"invoice": (invoice_name, placeholder("INV-1052.pdf"), "application/pdf")},
        )

    first = await create("INV-1052.pdf")
    assert first.status_code == 202, first.text
    before = await _counts(seeded)
    assert (await create("INV-1052.pdf")).json() == first.json()
    _reused(await create("INV-9999.pdf"))  # same bytes, other name: another request
    assert await _counts(seeded) == before
