"""Company control policy (B-38b ①): off by default, every member reads it, only an admin
changes it, and every change is one append-only audit event (who, old → new)."""

from collections.abc import Callable

import httpx
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent
from payproof.seed.identity import COMPANY_ID
from tests.api.test_contract import assert_matches
from tests.integration.factories import make_tenant
from tests.members import add_member

Auth = Callable[[str], dict[str, str]]
URL = "/v1/company/policy"


async def _events(db: AsyncSession) -> list[AuditEvent]:
    bind_tenant(db, COMPANY_ID)
    q = select(AuditEvent).where(AuditEvent.action == "company.policy_changed")
    return list(await db.scalars(q.order_by(AuditEvent.created_at, AuditEvent.id)))


async def test_off_by_default_and_readable_by_every_member(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    for user in ("u1", "u2", "u5"):
        r = await client.get(URL, headers=auth(user))
        assert r.status_code == 200, r.text
        assert_matches("CompanyPolicy", r.json())
        assert r.json() == {"maker_checker": False}
    assert (await client.get(URL)).status_code == 401


@pytest.mark.parametrize("user", ["u1", "u2", "u5"])  # operator, approver, readonly
async def test_only_an_admin_changes_it(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth, user: str
) -> None:
    r = await client.patch(URL, headers=auth(user), json={"maker_checker": True})
    assert r.status_code == 403, r.text
    assert r.json()["error"]["code"] == "FORBIDDEN"
    assert (await client.get(URL, headers=auth("u1"))).json() == {"maker_checker": False}
    assert await _events(seeded) == []


async def test_every_change_is_audited_and_a_repeat_is_not(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    admin = await add_member(seeded, "x_admin", "admin")
    for value in (True, True, False):
        r = await client.patch(URL, headers=auth("x_admin"), json={"maker_checker": value})
        assert r.status_code == 200, r.text
        assert_matches("CompanyPolicy", r.json())
        assert r.json() == {"maker_checker": value}
    events = await _events(seeded)
    assert [(e.actor_id, e.detail) for e in events] == [
        (admin, {"setting": "maker_checker", "from": False, "to": True}),
        (admin, {"setting": "maker_checker", "from": True, "to": False}),
    ]
    assert all(e.object_type == "company" and e.package_id is None for e in events)
    with pytest.raises(DBAPIError):  # append-only: the trigger refuses to rewrite history
        async with seeded.begin_nested():
            await seeded.execute(text("UPDATE audit_events SET message = 'x'"))


async def test_bad_body_and_other_tenant(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    await add_member(seeded, "x_admin", "admin")
    for body in ({}, {"maker_checker": "yes"}, {"maker_checker": True, "extra": 1}):
        r = await client.patch(URL, headers=auth("x_admin"), json=body)
        assert r.status_code in (400, 422), (body, r.text)
    other = await make_tenant(seeded)  # its policy stays untouched by our admin
    await client.patch(URL, headers=auth("x_admin"), json={"maker_checker": True})
    flag = await seeded.scalar(
        text("SELECT maker_checker FROM companies WHERE id = :id"), {"id": other.company.id}
    )
    assert flag is False
