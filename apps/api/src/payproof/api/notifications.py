"""The current user's notifications — never anyone else's, even in the same company."""

import datetime as dt
import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel
from sqlalchemy import ColumnElement, and_, func, or_, select

from payproof.api.deps import CurrentMember, Member, Session
from payproof.core.errors import NotFound
from payproof.core.i18n import pick
from payproof.core.paging import decode_cursor, encode_cursor
from payproof.domain.permissions import Permission, can
from payproof.repositories.models import Comment, InvoicePackage, Notification
from payproof.schemas.comments import CommentLink, TargetRef
from payproof.schemas.packages import PackageRef
from payproof.services.notifications import MENTION

router = APIRouter(tags=["notifications"])


class NotificationOut(BaseModel):
    id: uuid.UUID
    text: str
    package: PackageRef | None
    created_at: dt.datetime
    read_at: dt.datetime | None
    kind: str = "GENERAL"
    link: CommentLink | None = None


class NotificationPage(BaseModel):
    items: list[NotificationOut]
    next_cursor: str | None
    unread_count: int


def _mine(member: Member) -> ColumnElement[bool]:
    """The caller's notifications that may be delivered *now* (B-42): a mention only while the
    reader may still view packages, the package is live and the comment is not hidden."""
    mine = Notification.user_id == member.user_id
    if not can(member.role, Permission.VIEW):
        return and_(mine, Notification.kind != MENTION)
    live = (
        select(Comment.id)
        .join(InvoicePackage, InvoicePackage.id == Comment.package_id)
        .where(
            Comment.id == Notification.comment_id,
            Comment.hidden_at.is_(None),
            InvoicePackage.deleted_at.is_(None),
        )
        .exists()
    )
    return and_(mine, or_(Notification.kind != MENTION, live))


def _link(c: Comment | None) -> CommentLink | None:
    if c is None:
        return None
    return CommentLink(
        package_id=c.package_id, package_version=c.package_version, comment_id=c.id,
        anchor=f"comment-{c.id}", target=TargetRef.of(c),
    )  # fmt: skip


@router.get("/notifications")
async def list_notifications(
    session: Session,
    member: CurrentMember,
    unread_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: str | None = None,
) -> NotificationPage:
    mine = _mine(member)
    unread = await session.scalar(
        select(func.count()).select_from(Notification).where(mine, Notification.read_at.is_(None))
    )
    q = (
        select(Notification, InvoicePackage.invoice_number, Comment)
        .outerjoin(InvoicePackage, InvoicePackage.id == Notification.package_id)
        .outerjoin(Comment, Comment.id == Notification.comment_id)
        .where(mine)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    )
    if unread_only:
        q = q.where(Notification.read_at.is_(None))
    start = decode_cursor(cursor)
    rows = (await session.execute(q.offset(start).limit(limit + 1))).all()
    return NotificationPage(
        items=[
            NotificationOut(
                id=n.id,
                text=pick(n.text, n.text_en),
                package=PackageRef(id=n.package_id, invoice_number=number or "")
                if n.package_id
                else None,
                created_at=n.created_at,
                read_at=n.read_at,
                kind=n.kind,
                link=_link(comment),
            )
            for n, number, comment in rows[:limit]
        ],
        next_cursor=encode_cursor(start + limit) if len(rows) > limit else None,
        unread_count=unread or 0,
    )


@router.post("/notifications/{notification_id}/read", status_code=204)
async def mark_read(
    notification_id: uuid.UUID, session: Session, member: CurrentMember
) -> Response:
    n = await session.scalar(
        select(Notification).where(Notification.id == notification_id, _mine(member))
    )
    if n is None:
        raise NotFound  # also someone else's, or one not deliverable any more
    n.read_at = n.read_at or dt.datetime.now(dt.UTC)  # idempotent
    await session.commit()
    return Response(status_code=204)


@router.post("/notifications/read-all", status_code=204)
async def mark_all_read(session: Session, member: CurrentMember) -> Response:
    now = dt.datetime.now(dt.UTC)
    for n in await session.scalars(
        select(Notification).where(_mine(member), Notification.read_at.is_(None))
    ):
        n.read_at = now
    await session.commit()
    return Response(status_code=204)
