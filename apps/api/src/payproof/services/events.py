"""Live events (ADR-0010): a NOTIFY in the writing transaction, delivered only after COMMIT.
IDs only — clients refetch over REST with their own permissions."""

import json
import uuid
from enum import StrEnum
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import AuditEvent

CHANNEL = "payproof_events"


class LiveEventType(StrEnum):
    """Mirror of `LiveEventType` in packages/contracts/openapi.yaml."""

    PACKAGE_CREATED = "package.created"
    PACKAGE_UPDATED = "package.updated"
    PACKAGE_APPROVED = "package.approved"
    PACKAGE_EXPORTED = "package.exported"
    PACKAGE_DELETED = "package.deleted"
    TASK_CHANGED = "task.changed"
    NOTIFICATION_CREATED = "notification.created"
    REQUIREMENTS_CHANGED = "requirements.changed"
    COMMENT_CHANGED = "comment.changed"  # B-42: never a package change


_EXACT = {  # same table as packages/mocks/src/events.ts
    "package.created": LiveEventType.PACKAGE_CREATED,
    "package.deleted": LiveEventType.PACKAGE_DELETED,
    "approval.created": LiveEventType.PACKAGE_APPROVED,
    "export.created": LiveEventType.PACKAGE_EXPORTED,
    "requirements.updated": LiveEventType.REQUIREMENTS_CHANGED,
}


def event_type(action: str) -> LiveEventType:
    """Audit action → event type; every other action (document, field, link, …) is an update."""
    if action in _EXACT:
        return _EXACT[action]
    if action.startswith("comment."):
        return LiveEventType.COMMENT_CHANGED
    return (
        LiveEventType.TASK_CHANGED if action.startswith("task.") else LiveEventType.PACKAGE_UPDATED
    )


def _id(value: object) -> str | None:
    return None if value is None else str(value)


def live_event(e: AuditEvent) -> dict[str, Any]:
    return {
        "event_id": str(e.id),
        "company_id": str(e.company_id),
        "type": event_type(e.action).value,
        "package_id": _id(e.package_id),
        "package_version": e.package_version,
        "actor_id": _id(e.actor_id),
        "at": e.created_at.isoformat().replace("+00:00", "Z"),
    }


async def notify(session: AsyncSession, payload: dict[str, Any]) -> None:
    # pg_notify (not NOTIFY ...): the payload is a bound parameter; Postgres holds it until COMMIT
    await session.execute(select(func.pg_notify(CHANNEL, json.dumps(payload))))


async def publish(session: AsyncSession, event: AuditEvent) -> None:
    await notify(session, live_event(event))


REPLAY_LIMIT = 100  # a longer gap is not replayed: the client's refetch on reconnect covers it


async def replay(
    session: AsyncSession, company_id: uuid.UUID, last_event_id: str | None
) -> list[str]:
    """Missed events after `Last-Event-ID` (the audit table is the source, ADR-0010), oldest
    first. Unknown, foreign or malformed ids and gaps over REPLAY_LIMIT replay nothing."""
    try:
        last = uuid.UUID(last_event_id or "")
    except ValueError:
        return []
    mine = AuditEvent.company_id == company_id  # explicit, on top of the session's tenant filter
    at = await session.scalar(select(AuditEvent.created_at).where(AuditEvent.id == last, mine))
    if at is None:
        return []
    # one transaction shares one created_at and uuid7 is not ordered within a millisecond:
    # same-time siblings are sent again rather than risk missing one
    after = or_(
        AuditEvent.created_at > at, and_(AuditEvent.created_at == at, AuditEvent.id != last)
    )
    rows = (
        await session.scalars(
            select(AuditEvent)
            .where(mine, after)
            .order_by(AuditEvent.created_at, AuditEvent.id)
            .limit(REPLAY_LIMIT + 1)
        )
    ).all()
    if len(rows) > REPLAY_LIMIT:
        return []
    return [json.dumps(live_event(e)) for e in rows]
