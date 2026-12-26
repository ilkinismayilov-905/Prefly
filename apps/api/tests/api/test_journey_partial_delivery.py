"""I-46a: a partly delivered order (INV-1045) blocks the package on R-006 and stays blocked at
every door: approval, export and the audit trail show no approval or export was made."""

import uuid
from collections.abc import Callable

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.seed.fixtures import uid

Auth = Callable[[str], dict[str, str]]
PKG = uid("pkg_1045")  # NEEDS_FIX, R-006 FAIL
PATH = f"/v1/packages/{PKG}"


def _key(headers: dict[str, str]) -> dict[str, str]:
    return {**headers, "Idempotency-Key": str(uuid.uuid4())}


async def test_partial_delivery_blocks_approval_and_export(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    detail = (await client.get(PATH, headers=auth("u2"))).json()
    assert detail["status"] == "NEEDS_FIX"
    checks = {c["rule_id"]: c["outcome"] for c in detail["checks"]}
    assert checks["R-006"] == "FAIL"  # never PASS, never rounded away
    bound = {
        "expected_version": detail["version"],
        "expected_requirement_set_version": detail["requirement_set"]["version"],
    }
    approve = await client.post(
        f"{PATH}/approve", headers=_key(auth("u2")), json={**bound, "documents_reviewed": True}
    )
    assert approve.status_code == 409, approve.text
    error = approve.json()["error"]
    assert error["code"] == "PACKAGE_NOT_READY"
    assert [b["rule_id"] for b in error["details"]["blocking"]] == ["R-006"]
    export = await client.post(
        f"{PATH}/export", headers=_key(auth("u2")), json={**bound, "document_version_ids": []}
    )
    assert export.status_code in (400, 409), export.text
    after = (await client.get(PATH, headers=auth("u2"))).json()
    assert (after["status"], after["version"]) == ("NEEDS_FIX", detail["version"])
    audit = (await client.get(f"{PATH}/audit", headers=auth("u5"))).json()["items"]
    done = {e["action"] for e in audit}
    assert not done & {"approval.created", "export.created"}, done
