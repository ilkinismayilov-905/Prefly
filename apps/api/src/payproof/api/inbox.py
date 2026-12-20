"""Inbound mail review queue (B-43b): operators (EDIT_PACKAGE) see mail waiting for review
and retry failed processing. Mail never creates a package here; company comes from membership."""

import uuid
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends

from payproof.api.deps import Member, Session, require
from payproof.domain.permissions import Permission
from payproof.schemas import inbox as s
from payproof.services import inbox_review as svc

router = APIRouter(tags=["inbox"])
Operator = Annotated[Member, Depends(require(Permission.EDIT_PACKAGE))]


@router.get("/inbox/review")
async def list_inbox_review(session: Session, member: Operator) -> s.InboxReviewList:
    rows = await svc.review_queue(session, company_id=member.company_id)
    return s.InboxReviewList(
        items=[
            s.InboxReviewItem(
                id=r.id,
                provider=r.provider,
                received_at=r.received_at,
                status=cast("Literal['NEEDS_REVIEW', 'FAILED']", r.status),  # queue filter
            )
            for r in rows
        ]
    )


@router.post("/inbox/messages/{message_id}/reprocess", status_code=202)
async def reprocess_inbox_message(
    message_id: uuid.UUID, session: Session, member: Operator
) -> s.InboxReprocessAccepted:
    msg = await svc.reprocess(
        session, company_id=member.company_id, actor_id=member.user_id, message_id=message_id
    )
    return s.InboxReprocessAccepted(id=msg.id, status="RECEIVED")
