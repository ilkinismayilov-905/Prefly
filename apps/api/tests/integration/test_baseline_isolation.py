"""I-30 baseline: a second company, a second currency and two buyers whose invoices share a number
stay apart (the same invoice number is only a duplicate within one customer)."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Customer
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.services.package_query import load_states
from tests.integration.factories import add, add_fails, make_tenant, package


async def _numbers(db: AsyncSession, company: uuid.UUID) -> list[tuple[str | None, str | None]]:
    bind_tenant(db, company)
    return sorted((s.package.invoice_number, s.package.currency) for s in await load_states(db))


async def test_second_company_with_the_same_invoice_number_in_usd(db: AsyncSession) -> None:
    await seed(db)
    other = await make_tenant(db)
    await add(db, package(other, "INV-1042", currency="USD"))
    mine = await _numbers(db, uid("company_a"))
    async with AsyncSession(  # a session is bound to one tenant for good: the other gets its own
        bind=await db.connection(), join_transaction_mode="create_savepoint"
    ) as second:
        theirs = await _numbers(second, other.company.id)
    assert theirs == [("INV-1042", "USD")]
    assert ("INV-1042", "USD") not in mine
    assert len(mine) == 14


async def test_two_buyers_may_share_an_invoice_number_but_one_buyer_may_not(
    db: AsyncSession,
) -> None:
    t = await make_tenant(db)
    second = Customer(
        company_id=t.company.id, name="Başqa alıcı", external_id="C-X", voen="1402375612"
    )
    await add(db, second, package(t, "INV-7", currency="AZN"))
    await add(db, package(t, "INV-7", currency="USD", customer_id=second.id))
    assert await _numbers(db, t.company.id) == [("INV-7", "AZN"), ("INV-7", "USD")]
    await add_fails(db, package(t, "INV-7", currency="USD"))
