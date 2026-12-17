"""I-30 baseline: the three demo roles (operator u1, approver u2, auditor u5) on the core flow."""

from collections.abc import Callable

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.seed.fixtures import uid
from tests.api.test_approval_api import approve

Auth = Callable[[str], dict[str, str]]
ROLES = {"u1": "operator", "u2": "approver", "u5": "readonly"}


@pytest.mark.parametrize("user", ROLES)
async def test_every_role_reads_the_core_screens(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth, user: str
) -> None:
    me = await client.get("/v1/me", headers=auth(user))
    assert me.json()["role"] == ROLES[user]
    for path in ("/v1/dashboard", "/v1/packages", f"/v1/packages/{uid('pkg_1042')}"):
        assert (await client.get(path, headers=auth(user))).status_code == 200, path


async def test_auditor_changes_nothing(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    assert (await approve(client, auth, "pkg_1038", user="u5")).status_code == 403
    deleted = await client.delete(f"/v1/packages/{uid('pkg_1042')}", headers=auth("u5"))
    assert deleted.status_code == 403
    detail = (await client.get(f"/v1/packages/{uid('pkg_1038')}", headers=auth("u5"))).json()
    assert detail["status"] == "READY_FOR_APPROVAL"


async def test_operator_cannot_approve_but_approver_can(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    assert (await approve(client, auth, "pkg_1038", user="u1")).status_code == 403
    assert (await approve(client, auth, "pkg_1038", user="u2")).status_code == 200
