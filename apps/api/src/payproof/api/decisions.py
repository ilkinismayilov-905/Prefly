"""Decision journal (B-38a): return for revision and reject (approver only), resubmit
(operator), history (anyone who can view the package). Idempotent per package version."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select

from payproof.api.deps import Member, Session, require
from payproof.api.review import visible_package
from payproof.domain.decisions import DecisionKind
from payproof.domain.permissions import Permission
from payproof.repositories import package_reads as reads
from payproof.repositories.models import PackageDecision, RequirementSet
from payproof.schemas import decisions as s
from payproof.schemas.auth import UserRef
from payproof.services import decision_actions as actions
from payproof.services.decisions import journal

router = APIRouter(tags=["decisions"])
Viewer = Annotated[Member, Depends(require(Permission.VIEW))]
Approver = Annotated[Member, Depends(require(Permission.APPROVE_PACKAGE))]
Editor = Annotated[Member, Depends(require(Permission.EDIT_PACKAGE))]


async def _out(session: Session, rows: list[PackageDecision]) -> list[s.PackageDecision]:
    rs_ids = {r.requirement_set_id for r in rows if r.requirement_set_id}
    q = select(RequirementSet.id, RequirementSet.version).where(RequirementSet.id.in_(rs_ids))
    versions = dict((await session.execute(q)).tuples().all()) if rs_ids else {}
    people = {r.actor_id for r in rows} | {r.responsible_id for r in rows if r.responsible_id}
    users = await reads.owners(session, people)

    def ref(user_id: uuid.UUID | None) -> UserRef | None:
        if user_id is None:
            return None
        user, role = users[user_id]
        return UserRef(id=user.id, full_name=user.full_name, title=user.title, role=role)

    return [
        s.PackageDecision(
            id=r.id,
            kind=DecisionKind(r.kind),
            package_version=r.package_version,
            requirement_set_version=versions.get(r.requirement_set_id)
            if r.requirement_set_id
            else None,
            actor=ref(r.actor_id),
            reason=r.reason,
            required_work=r.required_work,
            responsible=ref(r.responsible_id),
            due_date=r.due_date,
            approval_id=r.approval_id,
            created_at=r.created_at,
        )
        for r in rows
    ]


async def _one(session: Session, row: PackageDecision) -> s.PackageDecision:
    await session.refresh(row)  # server defaults (created_at, seq)
    [out] = await _out(session, [row])
    await session.commit()
    return out


@router.get("/packages/{package_id}/decisions")
async def list_decisions(package_id: uuid.UUID, session: Session, _: Viewer) -> s.DecisionList:
    """Every decision and resubmission of every version, oldest first."""
    pkg = await visible_package(session, package_id)
    return s.DecisionList(items=await _out(session, await journal(session, pkg.id)))


@router.post("/packages/{package_id}/return-for-revision")
async def return_for_revision(
    package_id: uuid.UUID, body: s.ReturnForRevision, session: Session, member: Approver
) -> s.PackageDecision:
    done = await actions.return_for_revision(
        session,
        actor_id=member.user_id,
        package_id=package_id,
        expected_version=body.expected_version,
        expected_rule_set_version=body.expected_requirement_set_version,
        reason=body.reason,
        responsible_id=body.responsible_user_id,
        required_work=body.required_work,
        due_date=body.due_date,
    )
    return await _one(session, done.decision)


@router.post("/packages/{package_id}/reject")
async def reject_package(
    package_id: uuid.UUID, body: s.Reject, session: Session, member: Approver
) -> s.PackageDecision:
    done = await actions.reject(
        session,
        actor_id=member.user_id,
        package_id=package_id,
        expected_version=body.expected_version,
        expected_rule_set_version=body.expected_requirement_set_version,
        reason=body.reason,
    )
    return await _one(session, done.decision)


@router.post("/packages/{package_id}/resubmit")
async def resubmit_package(
    package_id: uuid.UUID, body: s.Resubmit, session: Session, member: Editor
) -> s.PackageDecision:
    row = await actions.resubmit(
        session,
        actor_id=member.user_id,
        package_id=package_id,
        expected_version=body.expected_version,
    )
    return await _one(session, row)
