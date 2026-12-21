"""Recording contract review items keeps the first candidate's evidence (page, quote, value)."""

import datetime as dt
import hashlib
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.extraction.contract_clauses import ClauseCandidate
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import ContractReviewItem, CustomerContract
from payproof.services.contract_reviews import record_review_items
from tests.integration.factories import Tenant, add, make_tenant

pytestmark = pytest.mark.asyncio

SHA = hashlib.sha256(b"contract-items").hexdigest()


async def _contract(db: AsyncSession) -> tuple[Tenant, CustomerContract]:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    contract = CustomerContract(
        company_id=t.company.id, customer_id=t.customer.id, version=1, status="ACTIVE",
        effective_from=dt.date(2026, 1, 1), sha256=SHA, filename="c.pdf",
        content_type="application/pdf", uploaded_by=uuid.uuid4(),
    )  # fmt: skip
    await add(db, contract)
    return t, contract


async def _record(
    db: AsyncSession,
    t: Tenant,
    contract: CustomerContract,
    candidates: list[ClauseCandidate],
    reference: dt.date,
    effective_to: dt.date | None,
) -> list[ContractReviewItem]:
    await record_review_items(
        db,
        company_id=t.company.id,
        customer_id=t.customer.id,
        contract_id=contract.id,
        candidates=candidates,
        reference=reference,
        effective_to=effective_to,
    )
    return list(
        await db.scalars(
            select(ContractReviewItem).where(ContractReviewItem.contract_id == contract.id)
        )
    )


async def test_conflicting_price_records_first_candidate_evidence(db: AsyncSession) -> None:
    t, contract = await _contract(db)
    candidates = [
        ClauseCandidate(kind="PRICE", value="1000.00", page=1, quote="Price: 1,000.00"),
        ClauseCandidate(kind="PRICE", value="1250.00", page=2, quote="Price: 1,250.00"),
    ]
    rows = await _record(db, t, contract, candidates, dt.date(2026, 5, 1), dt.date(2026, 12, 31))

    assert len(rows) == 1
    item = rows[0]
    assert item.status == "OPEN"
    assert item.reason == "CONFLICT"
    assert item.kind == "PRICE"
    assert item.value == "1000.00, 1250.00"
    assert item.page == 1
    assert item.quote == "Price: 1,000.00"
    assert item.proposed_value == "1000.00"


async def test_expired_contract_records_expired_item_with_no_page(db: AsyncSession) -> None:
    t, contract = await _contract(db)
    candidates = [ClauseCandidate(kind="PRICE", value="1000.00", page=1, quote="Price: 1,000.00")]
    rows = await _record(db, t, contract, candidates, dt.date(2026, 5, 2), dt.date(2026, 5, 1))

    assert len(rows) == 1
    item = rows[0]
    assert item.status == "OPEN"
    assert item.reason == "EXPIRED"
    assert item.kind is None
    assert item.value == "2026-05-01"
    assert item.page is None
    assert item.quote is None
    assert item.proposed_value is None
