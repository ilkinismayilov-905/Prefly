"""Every write that takes `expected_version`: a stale version → the stable 409 VERSION_CONFLICT
and nothing else — no state change, no audit row, no job, no live event (B-31b)."""

import uuid
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    ApprovalRecord,
    AuditEvent,
    Document,
    DocumentVersion,
    ExportRecord,
    ExtractedField,
    IdempotencyKey,
    InvoicePackage,
    Job,
    Notification,
    RequirementSet,
    ValidationRun,
)
from payproof.seed.extraction import field_id
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.seed.packages import version_id
from payproof.services import events
from tests.api.test_contract import assert_matches

Auth = Callable[[str], dict[str, str]]
PKG = uid("pkg_1036")  # seeded at v3: v2 is a real, stale version
P = f"/v1/packages/{PKG}"
STALE = 2
PDF = b"%PDF-1.7\n1 0 obj << /Type /Page >> endobj\n%%EOF stale"
COUNTED = [
    AuditEvent, Job, Notification, IdempotencyKey, ApprovalRecord, ExportRecord,
    DocumentVersion, RequirementSet, ValidationRun,
]  # fmt: skip


def _key() -> dict[str, str]:
    return {"Idempotency-Key": str(uuid.uuid4())}


async def _rule_set_version(client: httpx.AsyncClient, auth: Auth) -> int:
    v: int = (await client.get(P, headers=auth("u1"))).json()["requirement_set"]["version"]
    return v


async def _invoice_doc(db: AsyncSession) -> uuid.UUID:
    doc = await db.scalar(
        select(Document.id).where(Document.package_id == PKG, Document.type == "invoice")
    )
    assert doc is not None
    return doc


async def _send(
    case: str, client: httpx.AsyncClient, auth: Auth, db: AsyncSession
) -> httpx.Response:
    rs = await _rule_set_version(client, auth)
    if case == "confirm_match":
        body = {"order_id": str(uuid.uuid4()), "expected_version": STALE}
        return await client.post(f"{P}/matches", headers=auth("u1"), json=body)
    if case in ("validate", "signature-review"):
        return await client.post(
            f"{P}/{case}", headers=auth("u1"), json={"expected_version": STALE}
        )
    if case == "correct_field":
        body = {"value": "PO-777", "reason": "Mənbədən oxundu", "expected_version": STALE}
        f = field_id("pkg_1036", "invoice.po_ref")
        return await client.patch(f"/v1/fields/{f}", headers=auth("u1"), json=body)
    if case == "approve":
        body = {
            "expected_version": STALE,
            "expected_requirement_set_version": rs,
            "documents_reviewed": True,
        }
        return await client.post(f"{P}/approve", headers={**auth("u2"), **_key()}, json=body)
    if case == "export":
        body = {
            "expected_version": STALE,
            "expected_requirement_set_version": rs,
            "document_version_ids": [str(version_id("pkg_1036", "invoice", 1))],
        }
        return await client.post(f"{P}/export", headers={**auth("u1"), **_key()}, json=body)
    files = {"file": ("stale.pdf", PDF, "application/pdf")}
    form = {"expected_version": str(STALE)}
    if case == "upload_document":
        return await client.post(
            f"{P}/documents", headers={**auth("u1"), **_key()}, data={**form, "type": "delivery"},
            files=files,
        )  # fmt: skip
    assert case == "upload_version"
    path = f"/v1/documents/{await _invoice_doc(db)}/versions"
    return await client.post(path, headers={**auth("u1"), **_key()}, data=form, files=files)


async def _state(db: AsyncSession) -> dict[str, Any]:
    bind_tenant(db, COMPANY_ID)
    counts = {m.__name__: await db.scalar(select(func.count()).select_from(m)) for m in COUNTED}
    pkgs = (
        await db.execute(
            select(
                InvoicePackage.id, InvoicePackage.version, InvoicePackage.order_id,
                InvoicePackage.signature_reviewed_by, InvoicePackage.processing,
                InvoicePackage.problem_since,
            ).order_by(InvoicePackage.id)
        )
    ).all()  # fmt: skip
    fields = (
        await db.execute(
            select(ExtractedField.id, ExtractedField.normalized_value).order_by(ExtractedField.id)
        )
    ).all()
    return {"counts": counts, "packages": pkgs, "fields": fields}


CASES = [
    "confirm_match", "validate", "signature-review", "correct_field", "approve", "export",
    "upload_document", "upload_version",
]  # fmt: skip


@pytest.mark.parametrize("case", CASES)
async def test_stale_package_version_changes_nothing(
    case: str,
    client: httpx.AsyncClient,
    seeded: AsyncSession,
    auth: Auth,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[dict[str, Any]] = []
    real = events.notify

    async def spy(session: AsyncSession, payload: dict[str, Any]) -> None:
        sent.append(payload)
        await real(session, payload)

    monkeypatch.setattr(events, "notify", spy)
    before = await _state(seeded)
    r = await _send(case, client, auth, seeded)
    assert r.status_code == 409, r.text
    assert_matches("Error", r.json())
    error = r.json()["error"]
    assert error["code"] == "VERSION_CONFLICT"
    assert error["message"] == "Paket v3-ə yenilənib; səhifəni yeniləyin."
    assert (error["details"]["current_version"], error["details"]["expected_version"]) == (3, 2)
    assert await _state(seeded) == before
    assert sent == []  # no live event


async def test_stale_rule_set_version_changes_nothing(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    c1 = f"/v1/customers/{uid('c1')}/requirements"
    current = (await client.get(c1, headers=auth("u5"))).json()["items"][0]["version"]
    before = await _state(seeded)
    body = {
        "require_po": True, "require_delivery": True, "require_signature": False,
        "tolerance": "0.00", "effective_from": "2026-12-01",
        "reason": "Köhnə versiya ilə dəyişiklik cəhdi.", "expected_version": current + 1,
    }  # fmt: skip
    r = await client.post(c1, headers=auth("u2"), json=body)
    assert r.status_code == 409, r.text
    assert_matches("Error", r.json())
    assert r.json()["error"]["code"] == "VERSION_CONFLICT"
    assert r.json()["error"]["details"] == {
        "current_version": current,
        "expected_version": current + 1,
    }
    assert await _state(seeded) == before
