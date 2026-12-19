"""Mentions in internal comments (B-42): only active members of this company who may view the
package, chosen by user id. Anyone else — unknown, another company's, deactivated, an assignee —
gets the same 422, so the answer never tells whether such a person exists."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import InvalidInput
from payproof.core.i18n import Msg, tr
from payproof.domain.comments import MAX_MENTIONS, new_mentions
from payproof.domain.enums import Role
from payproof.domain.permissions import ROLE_PERMISSIONS, Permission
from payproof.repositories.base import TENANT_KEY
from payproof.repositories.models import Comment, InvoicePackage, Membership, User
from payproof.services.notifications import notify_mentions

VIEWERS = [r.value for r, perms in ROLE_PERMISSIONS.items() if Permission.VIEW in perms]
NOT_MENTIONABLE = Msg(
    "Bu şəxsi bu paketdə qeyd etmək olmaz.", "This person cannot be mentioned on this package."
)


async def mention_candidates(
    session: AsyncSession, *, q: str = "", limit: int = 20, ids: Sequence[uuid.UUID] = ()
) -> list[tuple[User, Role]]:
    """Active members of this company who may view packages, by name."""
    query = (
        select(User, Membership.role)
        .join(Membership, Membership.user_id == User.id)
        .where(
            Membership.company_id == session.info[TENANT_KEY],
            Membership.active.is_(True),
            Membership.role.in_(VIEWERS),
        )
        .order_by(User.full_name, User.id)
    )
    query = query.where(User.id.in_(list(ids))) if ids else query.limit(limit)
    if q.strip():
        query = query.where(User.full_name.icontains(q.strip(), autoescape=True))
    return [(u, Role(r)) for u, r in (await session.execute(query)).all()]


async def mentionable(session: AsyncSession, ids: Sequence[uuid.UUID]) -> list[uuid.UUID]:
    """All of `ids` (deduplicated, order kept) or one 422 for the whole request."""
    wanted = list(dict.fromkeys(ids))
    found = {u.id for u, _ in await mention_candidates(session, ids=wanted)} if wanted else set()
    if len(wanted) > MAX_MENTIONS or found != set(wanted):
        raise InvalidInput(
            NOT_MENTIONABLE,
            {"fields": {"mention_user_ids": tr(NOT_MENTIONABLE)}, "reason": "MENTION_NOT_ALLOWED"},
        )
    return wanted


async def notify_mentioned(
    session: AsyncSession, pkg: InvoicePackage, c: Comment
) -> list[uuid.UUID]:
    """A MENTION for each person the comment names now, except its author; the dedupe key
    (comment, person, kind) skips everyone this comment ever notified, also after an edit."""
    ids = new_mentions(c.mention_ids, author=c.author_id, earlier=set())
    if not ids:
        return []
    author = await session.get_one(User, c.author_id)
    what = pkg.invoice_number or "Paket"
    text = Msg(  # never the comment itself: a hidden comment must not survive in the bell
        f"{author.full_name} sizi {what} paketinin şərhində qeyd etdi.",
        f"{author.full_name} mentioned you in a comment on {what}.",
    )
    return await notify_mentions(session, pkg, c.id, ids, text)
