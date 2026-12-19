"""Internal comments (B-42): anyone who can view a package reads them; COMMENT writes, edits
one's own and hides one's own; MODERATE_COMMENTS hides anyone's and reads hidden text."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from payproof.api.deps import Member, Session, require
from payproof.domain.comments import shown
from payproof.domain.permissions import Permission
from payproof.repositories import package_reads as reads
from payproof.repositories.models import Comment
from payproof.schemas import comments as s
from payproof.schemas.auth import UserRef
from payproof.services import comment_edits as edits
from payproof.services import comments as svc
from payproof.services.mentions import mention_candidates

router = APIRouter(tags=["comments"])
Viewer = Annotated[Member, Depends(require(Permission.VIEW))]
Commenter = Annotated[Member, Depends(require(Permission.COMMENT))]


async def _out(session: Session, member: Member, rows: list[Comment]) -> list[s.Comment]:
    people = {r.author_id for r in rows} | {r.hidden_by for r in rows if r.hidden_by}
    people |= {u for r in rows for u in r.mention_ids}
    users = await reads.owners(session, people) if people else {}

    def ref(user_id: uuid.UUID) -> UserRef:
        user, role = users[user_id]
        return UserRef(id=user.id, full_name=user.full_name, title=user.title, role=role)

    out = []
    for r in rows:
        visible = shown(member.role, hidden=r.hidden_at is not None)  # text and mentions
        item = s.Comment(
            id=r.id, package_id=r.package_id, package_version=r.package_version,
            target=s.TargetRef.of(r), parent_id=r.parent_id, author=ref(r.author_id),
            body=r.body if visible else None,
            mentions=[ref(u) for u in r.mention_ids] if visible else [],
            created_at=r.created_at, edited_at=r.edited_at, hidden_at=r.hidden_at,
            hidden_by=ref(r.hidden_by) if r.hidden_by else None,
            hidden_reason=r.hidden_reason if visible else None,
        )  # fmt: skip
        out.append(item)
    return out


async def _one(session: Session, member: Member, row: Comment) -> s.Comment:
    [out] = await _out(session, member, [row])
    return out


@router.get("/packages/{package_id}/comments")
async def list_comments(package_id: uuid.UUID, session: Session, member: Viewer) -> s.CommentList:
    rows = await svc.package_comments(session, package_id)
    return s.CommentList(items=await _out(session, member, rows))


@router.post("/packages/{package_id}/comments", status_code=201)
async def create_comment(
    package_id: uuid.UUID, body: s.CreateComment, session: Session, member: Commenter
) -> s.Comment:
    t = body.target
    row = await svc.create_comment(
        session, actor_id=member.user_id, package_id=package_id, body=body.body,
        target=svc.Target(t.type, t.package_version, t.rule_id, t.field_path, t.task_id),
        parent_id=body.parent_id, mentions=body.mention_user_ids,
    )  # fmt: skip
    return await _one(session, member, row)


@router.get("/packages/{package_id}/mention-candidates")
async def list_mention_candidates(
    package_id: uuid.UUID,
    session: Session,
    _: Commenter,
    q: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> s.CandidateList:
    await svc.live_package(session, package_id)  # 404 for a deleted or foreign package
    found = await mention_candidates(session, q=q, limit=limit)
    return s.CandidateList(
        items=[UserRef(id=u.id, full_name=u.full_name, title=u.title, role=r) for u, r in found]
    )


@router.patch("/comments/{comment_id}")
async def edit_comment(
    comment_id: uuid.UUID, body: s.EditComment, session: Session, member: Commenter
) -> s.Comment:
    row = await edits.edit_comment(
        session, actor_id=member.user_id, comment_id=comment_id, body=body.body,
        mentions=body.mention_user_ids,
    )  # fmt: skip
    return await _one(session, member, row)


@router.post("/comments/{comment_id}/hide")
async def hide_comment(
    comment_id: uuid.UUID, body: s.HideComment, session: Session, member: Commenter
) -> s.Comment:
    row = await edits.hide_comment(
        session, actor_id=member.user_id, role=member.role, comment_id=comment_id,
        reason=body.reason,
    )  # fmt: skip
    return await _one(session, member, row)
