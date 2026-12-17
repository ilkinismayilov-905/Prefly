"""Two truly parallel requests (own sessions, own connections, committed data) on the same
version: exactly one effective result, one audit event, one job (B-31b). The other one gets
the same result (approve/export are idempotent per version), a replay, or 409."""

import asyncio
import uuid
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from payproof.core.db import get_session
from payproof.core.settings import get_settings
from payproof.main import create_app
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent, DocumentVersion, Job
from payproof.seed.extraction import field_id
from payproof.seed.files import store_placeholders
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.seed.packages import version_id
from payproof.storage.s3 import get_storage
from tests.integration.test_approval_parallel import committed  # noqa: F401 — fixture

Auth = Callable[[str], dict[str, str]]


@pytest.fixture
async def live(committed: AsyncEngine) -> AsyncIterator[httpx.AsyncClient]:  # noqa: F811
    """The dev app on committed data: every request gets its own session and connection."""
    app: FastAPI = create_app(get_settings().model_copy(update={"env": "dev"}))
    sessions = async_sessionmaker(committed, expire_on_commit=False)

    async def session() -> AsyncIterator[AsyncSession]:
        async with sessions() as s:
            yield s

    app.dependency_overrides[get_session] = session
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


async def _audits(engine: AsyncEngine, action: str, pkg: str) -> int:
    async with AsyncSession(engine) as s:
        bind_tenant(s, COMPANY_ID)
        q = select(func.count()).select_from(AuditEvent)
        q = q.where(AuditEvent.action == action, AuditEvent.package_id == uid(pkg))
        return int(await s.scalar(q) or 0)


async def _jobs(engine: AsyncEngine) -> int:
    async with AsyncSession(engine) as s:
        return int(await s.scalar(select(func.count()).select_from(Job)) or 0)


async def _detail(c: httpx.AsyncClient, auth: Auth, pkg: str) -> dict[str, Any]:
    d: dict[str, Any] = (await c.get(f"/v1/packages/{uid(pkg)}", headers=auth("u1"))).json()
    return d


def _key(headers: dict[str, str], key: str | None = None) -> dict[str, str]:
    return {**headers, "Idempotency-Key": key or str(uuid.uuid4())}


@pytest.mark.parametrize("same_key", [False, True])
async def test_parallel_approve(
    live: httpx.AsyncClient, db_engine: AsyncEngine, auth: Auth, same_key: bool
) -> None:
    d = await _detail(live, auth, "pkg_1038")
    body = {
        "expected_version": d["version"],
        "expected_requirement_set_version": d["requirement_set"]["version"],
        "documents_reviewed": True,
    }
    key = str(uuid.uuid4()) if same_key else None
    path = f"/v1/packages/{uid('pkg_1038')}/approve"
    before = await _audits(db_engine, "approval.created", "pkg_1038")
    a, b = await asyncio.gather(
        live.post(path, headers=_key(auth("u2"), key), json=body),
        live.post(path, headers=_key(auth("u2"), key), json=body),
    )
    assert (a.status_code, b.status_code) == (200, 200), (a.text, b.text)
    assert a.json() == b.json()  # one approval, the second request sees (or replays) it
    assert await _audits(db_engine, "approval.created", "pkg_1038") == before + 1


async def test_parallel_export(live: httpx.AsyncClient, db_engine: AsyncEngine, auth: Auth) -> None:
    async with AsyncSession(db_engine) as s:
        bind_tenant(s, COMPANY_ID)
        await store_placeholders(get_storage(), (await s.scalars(select(DocumentVersion))).all())
    d = await _detail(live, auth, "pkg_1035")  # APPROVED_READY
    body = {
        "expected_version": d["version"],
        "expected_requirement_set_version": d["requirement_set"]["version"],
        "document_version_ids": [str(version_id("pkg_1035", "invoice", 1))],
    }
    path = f"/v1/packages/{uid('pkg_1035')}/export"
    before = await _audits(db_engine, "export.created", "pkg_1035")
    a, b = await asyncio.gather(
        live.post(path, headers=_key(auth("u1")), json=body),
        live.post(path, headers=_key(auth("u1")), json=body),
    )
    assert (a.status_code, b.status_code) == (200, 200), (a.text, b.text)
    assert a.json()["export"] == b.json()["export"]
    assert await _audits(db_engine, "export.created", "pkg_1035") == before + 1


async def test_parallel_link_confirm(
    live: httpx.AsyncClient, db_engine: AsyncEngine, auth: Auth
) -> None:
    pkg = uid("pkg_1048")  # two candidates, no link yet
    items = (await live.get(f"/v1/packages/{pkg}/match-candidates", headers=auth("u1"))).json()
    path = f"/v1/packages/{pkg}/matches"
    before = await _audits(db_engine, "link.confirmed", "pkg_1048")
    rs = await asyncio.gather(
        *[
            live.post(
                path, headers=auth("u1"), json={"order_id": c["order_id"], "expected_version": 1}
            )
            for c in items["items"]
        ]
    )
    assert sorted(r.status_code for r in rs) == [200, 409], [r.text for r in rs]
    lost = next(r for r in rs if r.status_code == 409)
    assert lost.json()["error"]["code"] == "VERSION_CONFLICT"
    assert (await _detail(live, auth, "pkg_1048"))["version"] == 2  # one bump
    assert await _audits(db_engine, "link.confirmed", "pkg_1048") == before + 1


async def test_parallel_field_correction(
    live: httpx.AsyncClient, db_engine: AsyncEngine, auth: Auth
) -> None:
    path = f"/v1/fields/{field_id('pkg_1047', 'invoice.po_ref')}"
    before = await _audits(db_engine, "field.corrected", "pkg_1047")
    rs = await asyncio.gather(
        *[
            live.patch(
                path,
                headers=auth("u1"),
                json={"value": po, "reason": "Mənbədən oxundu", "expected_version": 1},
            )
            for po in ("PO-501", "PO-502")
        ]
    )
    assert sorted(r.status_code for r in rs) == [200, 409], [r.text for r in rs]
    assert (await _detail(live, auth, "pkg_1047"))["version"] == 2
    assert await _audits(db_engine, "field.corrected", "pkg_1047") == before + 1


async def test_parallel_upload_makes_one_job(
    live: httpx.AsyncClient, db_engine: AsyncEngine, auth: Auth
) -> None:
    jobs = await _jobs(db_engine)
    path = f"/v1/packages/{uid('pkg_1042')}/documents"
    pdf = b"%PDF-1.7\n1 0 obj << /Type /Page >> endobj\n%%EOF "
    rs = await asyncio.gather(
        *[
            live.post(
                path,
                headers=_key(auth("u1")),
                data={"expected_version": "1", "type": "delivery"},
                files={"file": (f"akt-{n}.pdf", pdf + n.encode(), "application/pdf")},
            )
            for n in ("a", "b")
        ]
    )
    assert sorted(r.status_code for r in rs) == [202, 409], [r.text for r in rs]
    assert await _jobs(db_engine) == jobs + 1
    assert (await _detail(live, auth, "pkg_1042"))["version"] == 2
