"""Decision journal over HTTP (B-38a): who may decide, contract shape, history across
versions, tenant boundary."""

import datetime as dt
import uuid
from collections.abc import Callable
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.seed.fixtures import uid
from tests.api.test_contract import assert_matches

Auth = Callable[[str], dict[str, str]]
PKG = uid("pkg_1038")  # READY_FOR_APPROVAL


async def _bound(client: httpx.AsyncClient, auth: Auth) -> dict[str, Any]:
    d = (await client.get(f"/v1/packages/{PKG}", headers=auth("u2"))).json()
    return {
        "expected_version": d["version"],
        "expected_requirement_set_version": d["requirement_set"]["version"],
    }


def _return_body(bound: dict[str, Any], **over: Any) -> dict[str, Any]:
    return {
        **bound,
        "reason": "Təhvil aktı imzasızdır",
        "responsible_user_id": str(uid("u1")),
        "required_work": "İmzalı aktı yükləyin",
        "due_date": (dt.datetime.now(dt.UTC).date() + dt.timedelta(days=5)).isoformat(),
        **over,
    }


async def test_operator_and_auditor_cannot_decide(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    bound = await _bound(client, auth)
    for user in ("u1", "u5"):  # operator, read-only auditor
        r = await client.post(
            f"/v1/packages/{PKG}/return-for-revision", headers=auth(user), json=_return_body(bound)
        )
        assert r.status_code == 403, r.text
        r = await client.post(
            f"/v1/packages/{PKG}/reject", headers=auth(user), json={**bound, "reason": "Rədd et"}
        )
        assert r.status_code == 403, r.text
    r = await client.get(f"/v1/packages/{PKG}/decisions", headers=auth("u5"))
    assert (r.status_code, r.json()) == (200, {"items": []})  # the auditor may read


async def test_return_resubmit_approve_history(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    bound = await _bound(client, auth)
    path = f"/v1/packages/{PKG}"
    r = await client.post(
        f"{path}/return-for-revision", headers=auth("u2"), json=_return_body(bound)
    )
    assert r.status_code == 200, r.text
    assert_matches("PackageDecision", r.json())
    assert r.json()["responsible"]["id"] == str(uid("u1"))
    assert (await client.get(path, headers=auth("u2"))).json()["status"] == "NEEDS_FIX"
    r = await client.post(f"{path}/resubmit", headers=auth("u1"), json={"expected_version": 1})
    assert r.status_code == 200, r.text
    bound = await _bound(client, auth)
    assert bound["expected_version"] == 2
    approve_headers = {**auth("u2"), "Idempotency-Key": str(uuid.uuid4())}
    r = await client.post(
        f"{path}/approve", headers=approve_headers, json={**bound, "documents_reviewed": True}
    )
    assert r.status_code == 200, r.text
    history = (await client.get(f"{path}/decisions", headers=auth("u1"))).json()
    assert_matches("DecisionList", history)
    assert [(e["kind"], e["package_version"]) for e in history["items"]] == [
        ("RETURN_FOR_REVISION", 1),
        ("RESUBMIT", 1),
        ("APPROVE", 2),
    ]
    assert history["items"][0]["reason"] == "Təhvil aktı imzasızdır"
    assert history["items"][2]["approval_id"] == r.json()["id"]


async def test_reject_blocks_approval_and_validates_input(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    bound = await _bound(client, auth)
    path = f"/v1/packages/{PKG}"
    short = await client.post(f"{path}/reject", headers=auth("u2"), json={**bound, "reason": "yox"})
    assert short.status_code == 422
    assert "reason" in short.json()["error"]["details"]["fields"]
    stale = {**bound, "expected_version": 9, "reason": "Faktura təkrardır"}
    assert (await client.post(f"{path}/reject", headers=auth("u2"), json=stale)).status_code == 409
    r = await client.post(
        f"{path}/reject", headers=auth("u2"), json={**bound, "reason": "Faktura təkrardır"}
    )
    assert r.status_code == 200, r.text
    assert_matches("PackageDecision", r.json())
    approve_headers = {**auth("u2"), "Idempotency-Key": str(uuid.uuid4())}
    blocked = await client.post(
        f"{path}/approve", headers=approve_headers, json={**bound, "documents_reviewed": True}
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "PACKAGE_NOT_READY"
    returned = await client.post(
        f"{path}/return-for-revision", headers=auth("u2"), json=_return_body(bound)
    )
    assert returned.status_code == 409  # one decision per version
    assert returned.json()["error"]["details"]["decision"] == "REJECT"


async def test_another_companys_package_is_not_found(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    other = uuid.uuid4()  # not visible to this tenant
    assert (
        await client.get(f"/v1/packages/{other}/decisions", headers=auth("u2"))
    ).status_code == 404
    body = {"expected_version": 1, "expected_requirement_set_version": 1, "reason": "Rədd edilir"}
    r = await client.post(f"/v1/packages/{other}/reject", headers=auth("u2"), json=body)
    assert r.status_code == 404
