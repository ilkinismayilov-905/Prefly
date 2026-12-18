"""Customer history and rule-set preview (B-34a): read-only views over audit and rule sets."""

import datetime as dt
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import NotFound
from payproof.domain.requirements import RuleProposal
from payproof.repositories.customers import CustomerRepository
from payproof.repositories.models import (
    ApprovalRecord,
    AuditEvent,
    InvoicePackage,
    RequirementSet,
)
from payproof.services.requirements import affected, check, invalidated, latest

RULES = (
    "require_po",
    "require_delivery",
    "require_signature",
    "tolerance",
    "price_tolerance",
    "effective_from",
)
ACTIONS = {
    "customer.created": "created",
    "customer.updated": "updated",
    "customer.archived": "archived",
    "customer.restored": "restored",
    "customer.requirements_approved": "requirements_approved",  # B-34b on: one per new version
}


@dataclass(frozen=True)
class Change:
    field: str
    before: str | None
    after: str | None


@dataclass(frozen=True)
class HistoryItem:
    id: uuid.UUID
    at: dt.datetime
    actor_id: uuid.UUID | None
    action: str
    changes: list[Change]


@dataclass(frozen=True)
class Preview:
    changes: list[Change]
    affected_packages: int
    approvals_invalidated: int


def _text(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    if isinstance(value, dt.date):
        return value.isoformat()
    return str(value)


def _diff(before: object | None, after: object, fields: tuple[str, ...]) -> list[Change]:
    changes = []
    for f in fields:
        old = _text(getattr(before, f)) if before is not None else None
        new = _text(after[f] if isinstance(after, Mapping) else getattr(after, f))
        if old != new:
            changes.append(Change(f, old, new))
    return changes


async def history(session: AsyncSession, customer_id: uuid.UUID) -> list[HistoryItem]:
    if await CustomerRepository(session).get(customer_id) is None:
        raise NotFound
    events = await session.scalars(
        select(AuditEvent).where(
            AuditEvent.object_type == "customer",
            AuditEvent.object_id == customer_id,
            AuditEvent.action.in_(list(ACTIONS)),
        )
    )
    found = events.all()
    items = [
        HistoryItem(
            e.id,
            e.created_at,
            e.actor_id,
            ACTIONS[e.action],
            [Change(c["field"], c["before"], c["after"]) for c in e.detail.get("changes", [])],
        )
        for e in found
    ]
    audited = {e.detail.get("requirement_set_id") for e in found}
    sets = await session.scalars(
        select(RequirementSet)
        .where(RequirementSet.customer_id == customer_id)
        .order_by(RequirementSet.version)
    )
    previous: RequirementSet | None = None
    for rs in sets.all():
        # versions approved before B-34b (seed) have no customer audit event: derived here
        if str(rs.id) not in audited:
            changes = _diff(previous, rs, RULES)
            items.append(
                HistoryItem(rs.id, rs.created_at, rs.approved_by, "requirements_approved", changes)
            )
        previous = rs
    # ids are uuid7: they order events of one transaction (same now())
    return sorted(items, key=lambda i: (i.at, i.id), reverse=True)


async def preview(session: AsyncSession, customer_id: uuid.UUID, proposed: RuleProposal) -> Preview:
    """Reads only. Same field validation as `requirements.create_rule_set` (minus the reason),
    and counts from the same queries it uses: the packages it bumps and re-validates once, and
    the valid approvals that bump invalidates."""
    if await CustomerRepository(session).get(customer_id) is None:
        raise NotFound
    current = await latest(session, customer_id)
    check(proposed, current, None)
    ids = affected(customer_id).with_only_columns(InvoicePackage.id)
    count = await session.scalar(select(func.count()).select_from(ids.subquery()))
    approvals = invalidated(ids).with_only_columns(ApprovalRecord.id).subquery()
    approved = await session.scalar(select(func.count()).select_from(approvals))
    return Preview(_diff(current, proposed, RULES), count or 0, approved or 0)
