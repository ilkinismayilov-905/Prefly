"""Integration tests for InboxAlias database constraints (B-43a slice 2a)."""

import pytest
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import InboxAlias
from tests.integration.factories import add, add_fails, make_tenant

pytestmark = pytest.mark.asyncio


async def test_active_alias_inserts_and_second_company_gets_own(db: AsyncSession) -> None:
    t1 = await make_tenant(db)
    t2 = await make_tenant(db)

    a1 = InboxAlias(company_id=t1.company.id, alias="abcdefghjkmn")
    a2 = InboxAlias(company_id=t2.company.id, alias="pqrstuvwxyz2")
    await add(db, a1, a2)

    assert a1.active is True
    assert a2.active is True
    assert a1.alias == "abcdefghjkmn"
    assert a2.alias == "pqrstuvwxyz2"


async def test_duplicate_alias_across_companies_fails(db: AsyncSession) -> None:
    t1 = await make_tenant(db)
    t2 = await make_tenant(db)

    await add(db, InboxAlias(company_id=t1.company.id, alias="23456789abcd"))
    await add_fails(db, InboxAlias(company_id=t2.company.id, alias="23456789abcd"))


async def test_two_active_aliases_in_same_company_fail(db: AsyncSession) -> None:
    t = await make_tenant(db)

    await add(db, InboxAlias(company_id=t.company.id, alias="3456789abcde"))
    await add_fails(db, InboxAlias(company_id=t.company.id, alias="456789abcdef"))


async def test_deactivated_alias_allows_new_active_alias(db: AsyncSession) -> None:
    t = await make_tenant(db)

    older = InboxAlias(company_id=t.company.id, alias="56789abcdefg", active=True)
    await add(db, older)
    older.active = False
    await db.flush()

    newer = InboxAlias(company_id=t.company.id, alias="6789abcdefgh", active=True)
    await add(db, newer)

    assert older.active is False
    assert newer.active is True


async def test_invalid_alias_format_fails(db: AsyncSession) -> None:
    t = await make_tenant(db)

    await add_fails(db, InboxAlias(company_id=t.company.id, alias="abcdefghikmn"))
    await add_fails(db, InboxAlias(company_id=t.company.id, alias="abcdefghjkm"))
    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            await add(db, InboxAlias(company_id=t.company.id, alias="abcdefghjkmnp"))
