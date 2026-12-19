"""S-37: `GET /v1/packages/{id}/allocations` — contract shape, read-only role, tenant 404."""

from collections.abc import Callable

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.seed.fixtures import uid
from tests.api.test_contract import assert_matches
from tests.integration.factories import make_tenant, package

Auth = Callable[[str], dict[str, str]]
PKG = uid("pkg_1038")


async def test_allocation_view_matches_the_contract(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    r = await client.get(f"/v1/packages/{PKG}/allocations", headers=auth("u5"))  # read-only
    assert r.status_code == 200, r.text
    assert_matches("AllocationView", r.json())
    assert r.json()["lines"]  # the linked order's lines


async def test_allocation_view_of_another_company_is_not_found(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    foreign = package(await make_tenant(seeded), "INV-X")
    seeded.add(foreign)
    await seeded.flush()
    r = await client.get(f"/v1/packages/{foreign.id}/allocations", headers=auth("u1"))
    assert r.status_code == 404
