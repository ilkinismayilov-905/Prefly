"""I-30 regression: INV-1043 names PO-328 while the confirmed order is PO-382. The mismatch is
visible with its message, the package is blocked, and approval is refused."""

from collections.abc import Callable

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.seed.fixtures import uid
from tests.api.test_approval_api import approve

Auth = Callable[[str], dict[str, str]]


async def test_po_mismatch_is_shown_and_blocks_approval(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    detail = (await client.get(f"/v1/packages/{uid('pkg_1043')}", headers=auth("u2"))).json()
    assert (detail["status"], detail["version"]) == ("NEEDS_FIX", 1)
    r002 = next(c for c in detail["checks"] if c["rule_id"] == "R-002")
    assert r002["outcome"] == "FAIL"
    assert "PO-328" in r002["message"] and "PO-382" in r002["message"]
    assert r002["evidence"], "the mismatch must point at its source"
    others = {c["rule_id"]: c["outcome"] for c in detail["checks"] if c["rule_id"] != "R-002"}
    assert set(others.values()) == {"PASS"}


async def test_approving_the_mismatched_package_is_refused(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    refused = await approve(client, auth, "pkg_1043")
    assert refused.status_code == 409
    error = refused.json()["error"]
    assert error["code"] == "PACKAGE_NOT_READY"
    assert [b["rule_id"] for b in error["details"]["blocking"]] == ["R-002"]
