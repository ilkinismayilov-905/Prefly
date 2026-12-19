"""Maker-checker over HTTP (B-38b ②): documented 403 shape, a repeat is refused the same way
and writes nothing, operator and auditor stay refused by role."""

import uuid
from collections.abc import Callable

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ApprovalRecord, AuditEvent, InvoicePackage
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from tests.members import add_member

Auth = Callable[[str], dict[str, str]]
PKG = uid("pkg_1038")  # READY_FOR_APPROVAL v1, rule set v2
BODY = {"expected_version": 1, "expected_requirement_set_version": 2, "documents_reviewed": True}


async def _approve(client: httpx.AsyncClient, auth: Auth, user: str) -> httpx.Response:
    headers = {**auth(user), "Idempotency-Key": str(uuid.uuid4())}
    return await client.post(f"/v1/packages/{PKG}/approve", headers=headers, json=BODY)


async def test_preparer_gets_documented_403_and_another_approver_approves(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    await add_member(seeded, "x_admin", "admin")
    await add_member(seeded, "x_approver", "approver")
    bind_tenant(seeded, COMPANY_ID)
    (await seeded.get_one(InvoicePackage, PKG)).owner_id = uid("u2")
    await seeded.flush()
    on = await client.patch(
        "/v1/company/policy", headers=auth("x_admin"), json={"maker_checker": True}
    )
    assert on.status_code == 200, on.text
    events = await seeded.scalar(select(func.count()).select_from(AuditEvent))
    for _ in range(2):  # a repeat is refused the same way, nothing is written
        r = await _approve(client, auth, "u2")
        assert r.status_code == 403, r.text
        err = r.json()["error"]
        assert err["code"] == "FORBIDDEN"
        assert err["details"] == {"reason": "SEPARATION_OF_DUTIES", "involvement": ["PREPARER"]}
    assert await seeded.scalar(select(func.count()).select_from(AuditEvent)) == events
    for user in ("u1", "u5"):  # operator, auditor: refused by role, policy or not
        r = await _approve(client, auth, user)
        assert r.status_code == 403
        assert r.json()["error"]["details"] == {}
    ok = await _approve(client, auth, "x_approver")
    assert ok.status_code == 200, ok.text
    approvals = select(func.count()).select_from(ApprovalRecord)
    assert await seeded.scalar(approvals.where(ApprovalRecord.package_id == PKG)) == 1
