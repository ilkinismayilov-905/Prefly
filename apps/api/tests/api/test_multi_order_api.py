"""S-37: `POST …/matches` with `mode` links several orders; `link.orders` lists them."""

import datetime as dt
from collections.abc import Callable

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import InvoicePackage, Order
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from tests.api.test_contract import assert_matches
from tests.integration.factories import make_tenant

Auth = Callable[[str], dict[str, str]]
PKG = uid("pkg_1038")


async def _extra_order(db: AsyncSession, customer_of: InvoicePackage, po: str) -> Order:
    o = Order(company_id=customer_of.company_id, customer_id=customer_of.customer_id,
              po_number=po, currency="AZN", order_date=dt.date(2026, 10, 30))  # fmt: skip
    db.add(o)
    await db.flush()
    return o


async def _post(client: httpx.AsyncClient, auth: Auth, body: dict[str, object]) -> httpx.Response:
    return await client.post(f"/v1/packages/{PKG}/matches", headers=auth("u1"), json=body)


async def test_add_and_remove_another_order(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    bind_tenant(seeded, COMPANY_ID)
    pkg = await seeded.get_one(InvoicePackage, PKG)
    primary, v = pkg.order_id, pkg.version
    extra = await _extra_order(seeded, pkg, "PO-SPLIT-9")
    r = await _post(client, auth, {"order_id": str(extra.id), "expected_version": v, "mode": "add"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert_matches("PackageDetail", body)
    assert body["version"] == v + 1
    assert [o["order_id"] for o in body["link"]["orders"]] == [str(primary), str(extra.id)]
    assert body["link"]["order_id"] == str(primary)  # single-order clients keep working
    again = await _post(
        client, auth, {"order_id": str(extra.id), "expected_version": v, "mode": "add"}
    )
    assert again.status_code == 200 and again.json()["version"] == v + 1  # retry: no change
    no = await _post(
        client, auth, {"order_id": str(primary), "expected_version": v + 1, "mode": "remove"}
    )
    assert no.status_code == 422 and no.json()["error"]["code"] == "VALIDATION_ERROR"
    r = await _post(
        client, auth, {"order_id": str(extra.id), "expected_version": v + 1, "mode": "remove"}
    )
    assert r.status_code == 200
    assert [o["order_id"] for o in r.json()["link"]["orders"]] == [str(primary)]


async def test_another_companys_order_is_not_linked(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    other = await make_tenant(seeded)  # before binding company A: its rows are B's
    foreign = Order(
        company_id=other.company.id,
        customer_id=other.customer.id,
        po_number="PO-FOREIGN",
        currency="AZN",
        order_date=dt.date(2026, 10, 30),
    )
    seeded.add(foreign)
    await seeded.flush()
    bind_tenant(seeded, COMPANY_ID)
    pkg = await seeded.get_one(InvoicePackage, PKG)
    body = {"order_id": str(foreign.id), "expected_version": pkg.version, "mode": "add"}
    r = await _post(client, auth, body)
    assert r.status_code == 422
    detail = (await client.get(f"/v1/packages/{PKG}", headers=auth("u1"))).json()
    assert [o["order_id"] for o in detail["link"]["orders"]] == [str(pkg.order_id)]


async def test_readonly_user_cannot_add_an_order(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    bind_tenant(seeded, COMPANY_ID)
    pkg = await seeded.get_one(InvoicePackage, PKG)
    extra = await _extra_order(seeded, pkg, "PO-SPLIT-10")
    body = {"order_id": str(extra.id), "expected_version": pkg.version, "mode": "add"}
    r = await client.post(f"/v1/packages/{PKG}/matches", headers=auth("u5"), json=body)
    assert r.status_code == 403
