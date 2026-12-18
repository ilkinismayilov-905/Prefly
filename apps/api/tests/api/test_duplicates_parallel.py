"""B-35b over HTTP: duplicate review + dismissal, job error details, and two parallel package
creations with the same normalised invoice number (exactly one package, one 409)."""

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
from payproof.repositories.models import (
    InvoicePackage,
)
from payproof.seed.fixtures import PACKAGES, uid
from payproof.seed.identity import COMPANY_ID
from payproof.services import package_create
from payproof.storage.s3 import get_storage
from tests.api.test_contract import assert_matches
from tests.integration.test_approval_parallel import committed  # noqa: F401 — fixture
from tests.integration.test_duplicates_service import demo_numbers
from tests.integration.test_upload_service import PDF, FakeStorage

Auth = Callable[[str], dict[str, str]]
PKG = uid("pkg_1042")
CUSTOMER = uid(PACKAGES["INV-1042"]["customer_id"])
REASON = {"reason": "Fərqli xidmət dövrü üçündür"}


@pytest.fixture
async def live(committed: AsyncEngine) -> AsyncIterator[httpx.AsyncClient]:  # noqa: F811
    """Committed data, a session and connection per request, files in memory."""
    app: FastAPI = create_app(get_settings().model_copy(update={"env": "dev"}))
    sessions = async_sessionmaker(committed, expire_on_commit=False)

    async def session() -> AsyncIterator[AsyncSession]:
        async with sessions() as s:
            yield s

    storage = FakeStorage()
    app.dependency_overrides[get_session] = session
    app.dependency_overrides[get_storage] = lambda: storage
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


async def test_parallel_creates_with_one_normalised_number_make_one_package(
    live: httpx.AsyncClient,
    committed: AsyncEngine,  # noqa: F811
    auth: Auth,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    demo_numbers(monkeypatch, {"a.pdf": "INV-9001", "b.pdf": "inv 9001"})
    real, seen = package_create._matches, set()

    async def blind_once(s: AsyncSession, pkg: InvoicePackage, sha: str) -> list[dict[str, Any]]:
        if id(pkg) not in seen:  # both pass the check, as in a real race: the index decides
            seen.add(id(pkg))
            return []
        return await real(s, pkg, sha)

    monkeypatch.setattr(package_create, "_matches", blind_once)

    async def create(name: str) -> httpx.Response:
        return await live.post(
            "/v1/packages",
            headers={**auth("u1"), "Idempotency-Key": str(uuid.uuid4())},
            data={"customer_id": str(CUSTOMER), "owner_id": str(uid("u1"))},
            files={"invoice": (name, PDF + name.encode())},
        )

    a, b = await asyncio.gather(create("a.pdf"), create("b.pdf"))
    won, lost = sorted([a, b], key=lambda r: r.status_code)
    assert (won.status_code, lost.status_code) == (202, 409), (a.text, b.text)
    error = lost.json()["error"]
    assert_matches("Error", lost.json())
    assert error["code"] == "DUPLICATE_INVOICE"
    [m] = error["details"]["matches"]
    assert m["package_id"] == won.json()["package_id"] and m["hard"] is True
    assert "SAME_NUMBER_AND_CUSTOMER" in m["reasons"]
    async with AsyncSession(committed) as s:
        bind_tenant(s, COMPANY_ID)
        q = select(func.count()).where(
            InvoicePackage.invoice_number_norm == "inv9001", InvoicePackage.deleted_at.is_(None)
        )
        assert await s.scalar(q) == 1
