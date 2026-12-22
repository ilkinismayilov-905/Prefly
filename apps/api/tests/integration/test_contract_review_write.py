"""Writing routed contract review items (B-44a)."""

import datetime as dt
import hashlib
import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.extraction.contract_clauses import ClauseCandidate
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ContractReviewItem, CustomerContract
from payproof.services.contract_reviews import record_review_items
from tests.integration.factories import add, make_tenant

pytestmark = pytest.mark.asyncio

SHA = hashlib.sha256(b"contract").hexdigest()


async def test_conflicting_prices_are_stored_as_one_open_item(db: AsyncSession) -> None:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    contract = CustomerContract(
        company_id=t.company.id,
        customer_id=t.customer.id,
        version=1,
        status="ACTIVE",
        effective_from=dt.date(2026, 1, 1),
        sha256=SHA,
        filename="contract.pdf",
        content_type="application/pdf",
        uploaded_by=uuid.uuid4(),
    )
    await add(db, contract)
    written = await record_review_items(
        db,
        company_id=t.company.id,
        customer_id=t.customer.id,
        contract_id=contract.id,
        candidates=[
            ClauseCandidate(kind="PRICE", value="1000.00", page=1, quote="Price: 1000.00"),
            ClauseCandidate(kind="PRICE", value="1200.00", page=2, quote="Price: 1200.00"),
        ],
        reference=dt.date(2026, 6, 1),
        effective_to=None,
    )
    assert written == 1
    [row] = (await db.scalars(select(ContractReviewItem))).all()
    assert (row.reason, row.kind, row.status) == ("CONFLICT", "PRICE", "OPEN")
    assert await db.scalar(select(func.count()).select_from(ContractReviewItem)) == 1
