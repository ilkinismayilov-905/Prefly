"""Who may be mentioned (B-42): active members of this company who may view the package. Every
other id gets one and the same answer, so a mention never reveals whether a person exists."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import InvalidInput
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Membership
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services.mentions import mention_candidates, mentionable
from tests.integration.factories import make_tenant


async def test_only_active_viewers_of_this_company(db: AsyncSession) -> None:
    other = await make_tenant(db)  # another company's real member
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    ids = {u.id for u, _ in await mention_candidates(db, limit=50)}
    assert {uid("u1"), uid("u2"), uid("u5")} <= ids
    assert uid("u3") not in ids and other.user.id not in ids  # assignee, foreign
    assert await mention_candidates(db, q="%") == []  # LIKE wildcards are literal
    assert await mentionable(db, [uid("u2"), uid("u5"), uid("u2")]) == [uid("u2"), uid("u5")]
    assert await mentionable(db, []) == []

    u5 = (await db.scalars(select(Membership).where(Membership.user_id == uid("u5")))).one()
    u5.active = False
    await db.flush()
    answers = set()
    for who in (other.user.id, uid("u3"), uid("u5"), uuid.uuid4()):  # + inactive, nobody
        with pytest.raises(InvalidInput) as e:
            await mentionable(db, [uid("u2"), who])
        answers.add(str((e.value.message, e.value.details)))
    assert len(answers) == 1 and "MENTION_NOT_ALLOWED" in answers.pop()
    with pytest.raises(InvalidInput):  # more than 20 people
        await mentionable(db, [uid("u2")] + [uuid.uuid4() for _ in range(20)])
