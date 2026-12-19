"""Synthetic extra members of the demo company (the fixtures have one approver, no admin)."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.models import Membership, User
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID


async def add_member(db: AsyncSession, slug: str, role: str) -> uuid.UUID:
    """`slug` like "x_admin"; `auth(slug)` then signs in as this user."""
    user = User(id=uid(slug), email=f"{slug}@members.test", full_name=slug, title=role)
    db.add(user)
    await db.flush()
    db.add(Membership(user_id=user.id, company_id=COMPANY_ID, role=role))
    await db.flush()
    return user.id
