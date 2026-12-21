"""Store contract clause review items routed from extracted candidates (B-44a)."""

import datetime as dt
import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import InvalidInput, NotFound
from payproof.core.i18n import Msg
from payproof.domain.contract_review import Candidate, route_for_review
from payproof.repositories.models import ContractReviewItem, InvoicePackage
from payproof.services import requirements
from payproof.services.audit import record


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


def _clean_note(note: str | None) -> str | None:
    cleaned = note.strip() if note is not None else ""
    if len(cleaned) > 500:
        raise InvalidInput(
            Msg("Qeyd 500 simvoldan uzun ola bilməz.", "Note max 500 chars."),
            {"fields": {"decision_note": "too_long"}},
        )
    return cleaned or None


def _parse_days(raw: str) -> int:
    try:
        days = int(raw.strip())
    except ValueError as exc:
        raise InvalidInput(
            Msg("Yanlış ödəniş müddəti.", "Invalid payment term days."),
            {"fields": {"proposed_value": raw}},
        ) from exc
    if days < 0:
        raise InvalidInput(
            Msg("Ödəniş müddəti mənfi ola bilməz.", "Negative payment term days."),
            {"fields": {"proposed_value": raw}},
        )
    return days


async def _load_item(
    session: AsyncSession, review_id: uuid.UUID, *, company_id: uuid.UUID | None = None
) -> ContractReviewItem:
    stmt = select(ContractReviewItem).where(ContractReviewItem.id == review_id)
    if company_id is not None:
        stmt = stmt.where(ContractReviewItem.company_id == company_id)
    item = await session.scalar(stmt.with_for_update())
    if item is None:
        raise NotFound
    return item


async def _audit(
    session: AsyncSession,
    actor_id: uuid.UUID,
    action: str,
    item_id: uuid.UUID,
    customer_id: uuid.UUID,
    contract_id: uuid.UUID,
    kind: str | None,
    from_status: str,
    to_status: str,
    **extra: object,
) -> None:
    detail: dict[str, object] = {
        "customer_id": str(customer_id),
        "contract_id": str(contract_id),
        "kind": kind,
        "from_status": from_status,
        "to_status": to_status,
        **extra,
    }
    await record(
        session,
        actor_id=actor_id,
        action=action,
        message=f"Contract review {item_id} {action.rsplit('.', 1)[-1]}",
        object_type="contract_review_item",
        object_id=item_id,
        detail=detail,
    )


async def impact_packages(
    session: AsyncSession, customer_id: uuid.UUID, *, company_id: uuid.UUID | None = None
) -> int:
    """Count live non-EXPORTED invoice packages of the customer."""
    stmt = requirements.affected(customer_id)
    if company_id is not None:
        stmt = stmt.where(InvoicePackage.company_id == company_id)
    return int(await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
