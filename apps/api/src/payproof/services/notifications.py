"""In-app notifications: one row per recipient, plus a live `notification.created` event so the
bell updates without a refresh (ADR-0010). Sent in the writing transaction — only on commit."""

import datetime as dt
import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.i18n import Msg
from payproof.repositories.models import InvoicePackage, Notification
from payproof.services import events

MENTION = "MENTION"


async def notify(
    session: AsyncSession, pkg: InvoicePackage, user_ids: Iterable[uuid.UUID], text: Msg
) -> list[Notification]:
    rows = [
        Notification(
            company_id=pkg.company_id, user_id=u, package_id=pkg.id, text=text.az, text_en=text.en
        )
        for u in dict.fromkeys(user_ids)  # one per person, order kept
    ]
    session.add_all(rows)
    await session.flush()
    for n in rows:
        await _signal(session, pkg, n.id, n.created_at)
    return rows


async def notify_mentions(
    session: AsyncSession,
    pkg: InvoicePackage,
    comment_id: uuid.UUID,
    user_ids: Iterable[uuid.UUID],
    text: Msg,
) -> list[uuid.UUID]:
    """B-42: one MENTION per (comment, person) — the unique index is the dedupe key, so a
    repeated mention, a retry or a parallel edit adds nothing and sends no second event."""
    done = set(
        await session.scalars(
            select(Notification.user_id).where(
                Notification.comment_id == comment_id, Notification.kind == MENTION
            )
        )
    )
    created: list[uuid.UUID] = []
    for u in dict.fromkeys(user_ids):
        if u in done:
            continue  # this person was already notified about this comment
        n = Notification(
            company_id=pkg.company_id, user_id=u, package_id=pkg.id, kind=MENTION,
            comment_id=comment_id, text=text.az, text_en=text.en,
        )  # fmt: skip
        try:
            async with session.begin_nested():  # a parallel writer won the same key: skip
                session.add(n)
                await session.flush()
        except IntegrityError:
            continue
        await _signal(session, pkg, n.id, n.created_at)
        created.append(u)
    return created


async def _signal(
    session: AsyncSession, pkg: InvoicePackage, notification_id: uuid.UUID, at: dt.datetime
) -> None:
    await events.notify(
        session,
        {
            "event_id": str(notification_id),
            "company_id": str(pkg.company_id),
            "type": events.LiveEventType.NOTIFICATION_CREATED.value,
            "package_id": str(pkg.id),
            "package_version": pkg.version,
            "actor_id": None,
            "at": at.isoformat().replace("+00:00", "Z"),
        },
    )
