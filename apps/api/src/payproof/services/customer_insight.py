"""Customer history and rule-set preview (B-34a): read-only views over audit and rule sets."""

import datetime as dt
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import NotFound
from payproof.repositories.customers import CustomerRepository
from payproof.repositories.models import (
    ApprovalRecord,
    AuditEvent,
    ExportRecord,
    InvoicePackage,
    RequirementSet,
)
from payproof.services.requirements import latest

RULES = ("require_po", "require_delivery", "require_signature", "tolerance", "effective_from")
ACTIONS = {
    "customer.created": "created",
    "customer.updated": "updated",
    "customer.archived": "archived",
    "customer.restored": "restored",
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
class ProposedRules:
    require_po: bool
    require_delivery: bool
    require_signature: bool
    tolerance: Decimal
    effective_from: dt.date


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
    items = [
        HistoryItem(
            e.id,
            e.created_at,
            e.actor_id,
            ACTIONS[e.action],
            [Change(c["field"], c["before"], c["after"]) for c in e.detail.get("changes", [])],
        )
        for e in events.all()
    ]
    sets = await session.scalars(
        select(RequirementSet)
        .where(RequirementSet.customer_id == customer_id)
        .order_by(RequirementSet.version)
    )
    previous: RequirementSet | None = None
    for rs in sets.all():
        changes = _diff(previous, rs, RULES)
        items.append(
            HistoryItem(rs.id, rs.created_at, rs.approved_by, "requirements_approved", changes)
        )
        previous = rs
    # ids are uuid7: they order events of one transaction (same now())
    return sorted(items, key=lambda i: (i.at, i.id), reverse=True)


async def preview(
    session: AsyncSession, customer_id: uuid.UUID, proposed: ProposedRules
) -> Preview:
    """Reads only. Minimal on purpose: the full validation/versioning of a proposal (and a
    price tolerance, which the backend does not have yet) come with B-34b. Counts mirror what
    `requirements.create_rule_set` would touch: packages whose current version is not exported,
    and of those the ones with a valid approval of that version."""
    if await CustomerRepository(session).get(customer_id) is None:
        raise NotFound
    current = await latest(session, customer_id)
    exported = select(ExportRecord.id).where(
        ExportRecord.package_id == InvoicePackage.id,
        ExportRecord.package_version == InvoicePackage.version,
    )
    affected = select(InvoicePackage.id).where(
        InvoicePackage.customer_id == customer_id,
        InvoicePackage.deleted_at.is_(None),
        InvoicePackage.processing.is_(False),
        ~exported.exists(),
    )
    count = await session.scalar(select(func.count()).select_from(affected.subquery()))
    approved = await session.scalar(
        select(func.count(func.distinct(ApprovalRecord.package_id)))
        .join(InvoicePackage, InvoicePackage.id == ApprovalRecord.package_id)
        .where(
            ApprovalRecord.valid.is_(True),
            ApprovalRecord.package_version == InvoicePackage.version,
            ApprovalRecord.package_id.in_(affected),
        )
    )
    return Preview(_diff(current, proposed, RULES), count or 0, approved or 0)
