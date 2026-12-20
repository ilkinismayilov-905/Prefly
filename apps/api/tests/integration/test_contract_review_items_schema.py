"""Contract review items table (B-44a): DB rules for routed contract review items."""

import datetime as dt
import hashlib
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ContractReviewItem, CustomerContract
from tests.integration.factories import add, add_fails, make_tenant

pytestmark = pytest.mark.asyncio

SHA = hashlib.sha256(b"contract").hexdigest()


def _item(t: object, contract_id: uuid.UUID, **over: object) -> ContractReviewItem:
    base: dict[str, object] = {
        "company_id": t.company.id,  # type: ignore[attr-defined]
        "customer_id": t.customer.id,  # type: ignore[attr-defined]
        "contract_id": contract_id,
        "reason": "CONFLICT",
        "kind": "PRICE",
        "value": "1000.00, 1200.00",
        "status": "OPEN",
    }
    base.update(over)
    return ContractReviewItem(**base)


async def _contract(db: AsyncSession, t: object) -> uuid.UUID:
    contract = CustomerContract(
        company_id=t.company.id,  # type: ignore[attr-defined]
        customer_id=t.customer.id,  # type: ignore[attr-defined]
        version=1,
        status="ACTIVE",
        effective_from=dt.date(2026, 1, 1),
        sha256=SHA,
        filename="contract.pdf",
        content_type="application/pdf",
        uploaded_by=uuid.uuid4(),
    )
    await add(db, contract)
    return contract.id


async def test_valid_review_item_is_stored(db: AsyncSession) -> None:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    await add(db, _item(t, await _contract(db, t)))


async def test_unknown_reason_is_rejected(db: AsyncSession) -> None:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    await add_fails(db, _item(t, await _contract(db, t), reason="UNREADABLE"))


async def test_unknown_status_is_rejected(db: AsyncSession) -> None:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    await add_fails(db, _item(t, await _contract(db, t), status="CLOSED"))
