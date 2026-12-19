"""S-37: `additional=true` adds an order / delivery document; a second invoice is refused
before anything is stored (no storage call, so this runs without MinIO)."""

import uuid
from collections.abc import Callable

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.seed.fixtures import uid

Auth = Callable[[str], dict[str, str]]
PDF = b"%PDF-1.7\n1 0 obj << /Type /Page >> endobj\n%%EOF"


async def test_a_second_invoice_is_refused(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    r = await client.post(
        f"/v1/packages/{uid('pkg_1035')}/documents",
        headers={**auth("u1"), "Idempotency-Key": str(uuid.uuid4())},
        data={"expected_version": "1", "type": "invoice", "additional": "true"},
        files={"file": ("a.pdf", PDF, "application/pdf")},
    )
    assert r.status_code == 422
    assert r.json()["error"]["details"]["fields"] == {"additional": "faktura üçün deyil"}
