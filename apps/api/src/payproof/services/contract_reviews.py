"""Store contract clause review items routed from extracted candidates (B-44a)."""

import datetime as dt
import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.contract_review import Candidate, route_for_review
from payproof.repositories.models import ContractReviewItem


async def record_review_items(
    session: AsyncSession,
    *,
    company_id: uuid.UUID,
    customer_id: uuid.UUID,
    contract_id: uuid.UUID,
    candidates: Sequence[Candidate],
    reference: dt.date,
    effective_to: dt.date | None,
) -> int:
    """Insert one OPEN item per routed review reason; the caller owns the transaction."""
    items = route_for_review(candidates, reference, effective_to)
    for item in items:
        session.add(
            ContractReviewItem(
                company_id=company_id,
                customer_id=customer_id,
                contract_id=contract_id,
                reason=item.reason,
                kind=item.kind,
                value=item.value,
                status="OPEN",
            )
        )
    await session.flush()
    return len(items)
