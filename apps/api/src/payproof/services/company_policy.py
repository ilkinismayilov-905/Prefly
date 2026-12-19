"""Company control policy (B-38b). The company row lock orders a policy change against
approvals: an approval reads the flag under a share lock, a change takes the row exclusively,
so an approval never runs half under the old and half under the new policy."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import TENANT_KEY
from payproof.repositories.models import Company
from payproof.services.audit import record


async def maker_checker_on(session: AsyncSession) -> bool:
    """The caller's company flag, share-locked until the transaction ends."""
    q = select(Company.maker_checker).where(Company.id == session.info[TENANT_KEY])
    return bool(await session.scalar(q.with_for_update(read=True)))


async def current(session: AsyncSession) -> bool:
    q = select(Company.maker_checker).where(Company.id == session.info[TENANT_KEY])
    return bool(await session.scalar(q))


async def set_maker_checker(session: AsyncSession, *, actor_id: uuid.UUID, value: bool) -> bool:
    """One audit event per real change (who, old → new); the same value writes nothing."""
    q = select(Company).where(Company.id == session.info[TENANT_KEY]).with_for_update()
    company = (await session.scalars(q)).one()
    old = company.maker_checker
    if old == value:
        return value
    company.maker_checker = value
    await record(
        session,
        actor_id=actor_id,
        action="company.policy_changed",
        message=f"Maker-checker siyasəti: {'aktiv' if old else 'deaktiv'} → "
        f"{'aktiv' if value else 'deaktiv'}",
        object_type="company",
        object_id=company.id,
        detail={"setting": "maker_checker", "from": old, "to": value},
    )
    return value
