"""Store contract clause review items routed from extracted candidates (B-44a)."""

import datetime as dt
import uuid
from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput, NotFound
from payproof.core.i18n import Msg
from payproof.domain.contract_review import route_for_review
from payproof.extraction.contract_clauses import ClauseCandidate
from payproof.repositories.models import ContractReviewItem, InvoicePackage
from payproof.services import requirements
from payproof.services.audit import record


async def record_review_items(
    session: AsyncSession,
    *,
    company_id: uuid.UUID,
    customer_id: uuid.UUID,
    contract_id: uuid.UUID,
    candidates: Sequence[ClauseCandidate],
    reference: dt.date,
    effective_to: dt.date | None,
) -> int:
    """Insert one OPEN item per routed review reason; the caller owns the transaction."""
    first_by_kind: dict[str, ClauseCandidate] = {}
    for candidate in candidates:
        first_by_kind.setdefault(candidate.kind, candidate)
    items = route_for_review(candidates, reference, effective_to)
    for item in items:
        first = first_by_kind.get(item.kind) if item.kind is not None else None
        session.add(
            ContractReviewItem(
                company_id=company_id,
                customer_id=customer_id,
                contract_id=contract_id,
                reason=item.reason,
                kind=item.kind,
                value=item.value,
                proposed_value=first.value if first is not None else None,
                page=first.page if first is not None else None,
                quote=first.quote if first is not None else None,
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


async def accept_review(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    review_id: uuid.UUID,
    expected_version: int | None = None,
    note: str | None = None,
    company_id: uuid.UUID | None = None,
) -> ContractReviewItem:
    item = await _load_item(session, review_id, company_id=company_id)
    if item.status != "OPEN":
        raise Conflict(
            Msg("Baxış elementi açıq deyil.", "Review item is not open."), {"status": item.status}
        )
    clean_note = _clean_note(note)
    item_id, customer_id, contract_id, kind, proposed, rs = (
        item.id,
        item.customer_id,
        item.contract_id,
        item.kind,
        item.proposed_value,
        None,
    )
    if kind == "PAYMENT_TERM_DAYS" and proposed is not None and proposed.strip():
        days = _parse_days(proposed)
        current = await requirements.latest(session, customer_id)
        version = current.version if current else 0
        if expected_version != version:
            raise Conflict(
                Msg(f"Qayda dəsti v{version}-ə yenilənib.", f"Rule set updated to v{version}."),
                {"current_version": version, "expected_version": expected_version},
            )
        today = dt.datetime.now(dt.UTC).date()
        eff = max(today, current.effective_from) if current and current.effective_from else today
        reason = (
            clean_note
            if clean_note and len(clean_note) >= 5
            else f"Contract review: PAYMENT_TERM_DAYS={days}"
        )
        new = requirements.NewRules(
            require_po=current.require_po if current else False,
            require_delivery=current.require_delivery if current else False,
            require_signature=current.require_signature if current else False,
            tolerance=current.tolerance if current else Decimal("0"),
            price_tolerance=current.price_tolerance if current else None,
            payment_term_days=days,
            effective_from=eff,
            reason=reason,
            expected_version=version,
        )
        rs = await requirements.create_rule_set(
            session, actor_id=actor_id, customer_id=customer_id, new=new, commit=False
        )
    item.status, item.decided_by, item.decided_at, item.decision_note = (
        "ACCEPTED",
        actor_id,
        dt.datetime.now(dt.UTC),
        clean_note,
    )
    extra: dict[str, object] = {
        **({"decision_note": clean_note} if clean_note is not None else {}),
        **(
            {"requirement_set_id": str(rs.id), "requirement_set_version": rs.version}
            if rs is not None
            else {}
        ),
    }
    await _audit(
        session,
        actor_id,
        "contract_review.accepted",
        item_id,
        customer_id,
        contract_id,
        kind,
        "OPEN",
        "ACCEPTED",
        **extra,
    )
    await session.commit()
    return item


async def dismiss_review(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    review_id: uuid.UUID,
    note: str | None = None,
    company_id: uuid.UUID | None = None,
) -> ContractReviewItem:
    item = await _load_item(session, review_id, company_id=company_id)
    if item.status != "OPEN":
        raise Conflict(
            Msg("Baxış elementi açıq deyil.", "Review item is not open."), {"status": item.status}
        )
    clean_note = _clean_note(note)
    item.status, item.decided_by, item.decided_at, item.decision_note = (
        "DISMISSED",
        actor_id,
        dt.datetime.now(dt.UTC),
        clean_note,
    )
    await _audit(
        session,
        actor_id,
        "contract_review.dismissed",
        item.id,
        item.customer_id,
        item.contract_id,
        item.kind,
        "OPEN",
        "DISMISSED",
        decision_note=clean_note,
    )
    await session.commit()
    return item


async def reopen_review(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    review_id: uuid.UUID,
    company_id: uuid.UUID | None = None,
) -> ContractReviewItem:
    item = await _load_item(session, review_id, company_id=company_id)
    if item.status not in ("ACCEPTED", "DISMISSED"):
        raise Conflict(
            Msg("Baxış elementi artıq açıqdır.", "Review item is already open."),
            {"status": item.status},
        )
    prev = item.status
    item.status, item.decided_by, item.decided_at, item.decision_note = "OPEN", None, None, None
    await _audit(
        session,
        actor_id,
        "contract_review.reopened",
        item.id,
        item.customer_id,
        item.contract_id,
        item.kind,
        prev,
        "OPEN",
    )
    await session.commit()
    return item
