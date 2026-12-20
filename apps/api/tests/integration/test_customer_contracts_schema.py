"""Customer contract table (B-44a): DB rules that the domain relies on."""

import datetime as dt
import hashlib
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import CustomerContract
from tests.integration.factories import add, add_fails, make_tenant

pytestmark = pytest.mark.asyncio

SHA = hashlib.sha256(b"contract").hexdigest()


def _contract(t: object, **over: object) -> CustomerContract:
    base: dict[str, object] = {
        "company_id": t.company.id,  # type: ignore[attr-defined]
        "customer_id": t.customer.id,  # type: ignore[attr-defined]
        "version": 1,
        "status": "ACTIVE",
        "effective_from": dt.date(2026, 1, 1),
        "sha256": SHA,
        "filename": "contract.pdf",
        "content_type": "application/pdf",
        "uploaded_by": uuid.uuid4(),
    }
    base.update(over)
    return CustomerContract(**base)


async def test_valid_contract_is_stored(db: AsyncSession) -> None:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    await add(db, _contract(t))


async def test_unknown_status_is_rejected(db: AsyncSession) -> None:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    await add_fails(db, _contract(t, status="DRAFT"))


async def test_effective_end_must_follow_start(db: AsyncSession) -> None:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    await add_fails(
        db,
        _contract(t, effective_from=dt.date(2026, 2, 1), effective_to=dt.date(2026, 1, 1)),
    )


async def test_version_is_unique_per_customer(db: AsyncSession) -> None:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    await add(db, _contract(t))
    await add_fails(db, _contract(t))
