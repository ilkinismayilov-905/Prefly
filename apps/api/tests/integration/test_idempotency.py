import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import IdempotencyKeyReused
from payproof.repositories.base import bind_tenant
from payproof.services import idempotency
from tests.integration.factories import Tenant

H1, H2 = "a" * 64, "b" * 64
U1, U2 = uuid.uuid4(), uuid.uuid4()


async def test_first_call_runs_then_replays(db: AsyncSession, a: Tenant) -> None:
    bind_tenant(db, a.company.id)
    key = uuid.uuid4()
    claim = idempotency.claim
    assert await claim(db, endpoint="upload", key=key, request_hash=H1, actor_id=U1) is None
    await idempotency.complete(db, endpoint="upload", key=key, status_code=202, body={"x": 1})
    replay = await claim(db, endpoint="upload", key=key, request_hash=H1, actor_id=U1)
    assert replay == idempotency.Replay(202, {"x": 1})
    with pytest.raises(IdempotencyKeyReused):
        await claim(db, endpoint="upload", key=key, request_hash=H2, actor_id=U1)
    # the same key on another endpoint is another request
    assert await claim(db, endpoint="approve", key=key, request_hash=H2, actor_id=U1) is None


async def test_another_users_request_is_never_replayed(db: AsyncSession, a: Tenant) -> None:
    bind_tenant(db, a.company.id)
    key = uuid.uuid4()
    assert await idempotency.claim(db, endpoint="u", key=key, request_hash=H1, actor_id=U1) is None
    await idempotency.complete(db, endpoint="u", key=key, status_code=200, body={"mine": True})
    with pytest.raises(IdempotencyKeyReused):  # same key, same body, other user
        await idempotency.claim(db, endpoint="u", key=key, request_hash=H1, actor_id=U2)


async def test_keys_are_per_company(db: AsyncSession, a: Tenant, b: Tenant) -> None:
    key = uuid.uuid4()
    bind_tenant(db, a.company.id)
    assert await idempotency.claim(db, endpoint="up", key=key, request_hash=H1, actor_id=U1) is None
    other = AsyncSession(bind=await db.connection(), join_transaction_mode="create_savepoint")
    bind_tenant(other, b.company.id)  # a session serves one tenant
    assert (
        await idempotency.claim(other, endpoint="up", key=key, request_hash=H2, actor_id=U1)
    ) is None
    await other.close()
