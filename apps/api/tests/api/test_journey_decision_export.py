"""I-46a: one chain over HTTP — return for revision, resubmit, approve, export, audit — and what
a stale or unauthorised caller gets at each step."""

import datetime as dt
import uuid
from collections.abc import Callable
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import DocumentVersion
from payproof.seed.files import store_placeholders
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.seed.packages import version_id
from payproof.storage.s3 import get_storage

Auth = Callable[[str], dict[str, str]]
PKG = uid("pkg_1038")  # READY_FOR_APPROVAL
PATH = f"/v1/packages/{PKG}"


def _key(headers: dict[str, str]) -> dict[str, str]:
    return {**headers, "Idempotency-Key": str(uuid.uuid4())}


async def _bound(client: httpx.AsyncClient, auth: Auth) -> dict[str, Any]:
    d = (await client.get(PATH, headers=auth("u2"))).json()
    return {
        "expected_version": d["version"],
        "expected_requirement_set_version": d["requirement_set"]["version"],
    }


async def test_return_resubmit_approve_export_and_the_audit_trail(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    bind_tenant(seeded, COMPANY_ID)
    await store_placeholders(get_storage(), (await seeded.scalars(select(DocumentVersion))).all())
    first = await _bound(client, auth)
    due = (dt.datetime.now(dt.UTC).date() + dt.timedelta(days=5)).isoformat()
    returned = await client.post(
        f"{PATH}/return-for-revision",
        headers=auth("u2"),
        json={
            **first,
            "reason": "Təhvil aktı imzasızdır",
            "responsible_user_id": str(uid("u1")),
            "required_work": "İmzalı aktı yükləyin",
            "due_date": due,
        },
    )
    assert returned.status_code == 200, returned.text
    resubmit = await client.post(
        f"{PATH}/resubmit", headers=auth("u1"), json={"expected_version": 1}
    )
    assert resubmit.status_code == 200, resubmit.text

    second = await _bound(client, auth)
    assert second["expected_version"] == 2

    # a decision made on the old version is refused, and it leaves nothing behind
    stale = await client.post(
        f"{PATH}/approve", headers=_key(auth("u2")), json={**first, "documents_reviewed": True}
    )
    assert stale.status_code == 409, stale.text

    approve_body = {**second, "documents_reviewed": True}
    approved = await client.post(f"{PATH}/approve", headers=_key(auth("u2")), json=approve_body)
    assert approved.status_code == 200, approved.text
    # an operator cannot approve or export
    assert (
        await client.post(f"{PATH}/approve", headers=_key(auth("u1")), json=approve_body)
    ).status_code == 403

    exported = await client.post(
        f"{PATH}/export",
        headers=_key(auth("u2")),
        json={
            **second,
            "document_version_ids": [str(version_id("pkg_1038", "invoice", 1))],
        },
    )
    assert exported.status_code == 200, exported.text
    assert (await client.get(PATH, headers=auth("u2"))).json()["status"] == "EXPORTED"

    # the auditor reads the whole chain, in order, and cannot change anything
    audit = (await client.get(f"{PATH}/audit", headers=auth("u5"))).json()["items"]
    actions = [e["action"] for e in reversed(audit)]
    for earlier, later in [
        ("decision.returned", "decision.resubmitted"),
        ("decision.resubmitted", "approval.created"),
        ("approval.created", "export.created"),
    ]:
        assert earlier in actions and later in actions, (earlier, later, actions)
        assert actions.index(earlier) < actions.index(later), actions
    assert (
        await client.post(f"{PATH}/approve", headers=_key(auth("u5")), json=approve_body)
    ).status_code == 403
