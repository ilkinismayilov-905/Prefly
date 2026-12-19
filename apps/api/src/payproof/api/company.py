"""`/v1/company/policy` — every member reads it; only an admin changes it (B-38b)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, StrictBool

from payproof.api.deps import Member, Session, require
from payproof.domain.permissions import Permission
from payproof.services import company_policy

router = APIRouter(tags=["auth"])
Viewer = Annotated[Member, Depends(require(Permission.VIEW))]
PolicyKeeper = Annotated[Member, Depends(require(Permission.MANAGE_COMPANY_POLICY))]


class CompanyPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    maker_checker: StrictBool


@router.get("/company/policy")
async def get_company_policy(session: Session, _: Viewer) -> CompanyPolicy:
    return CompanyPolicy(maker_checker=await company_policy.current(session))


@router.patch("/company/policy")
async def update_company_policy(
    body: CompanyPolicy, session: Session, member: PolicyKeeper
) -> CompanyPolicy:
    value = await company_policy.set_maker_checker(
        session, actor_id=member.user_id, value=body.maker_checker
    )
    await session.commit()
    return CompanyPolicy(maker_checker=value)
