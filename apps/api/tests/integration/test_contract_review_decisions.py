"""Contract review decisions (B-44a / W-44 ②③): transitions, conflicts and rule versions."""

import datetime as dt
import hashlib
import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent, ContractReviewItem, CustomerContract
from payproof.services import contract_reviews as svc
from payproof.services import requirements
from tests.integration.factories import Tenant, add, make_tenant

pytestmark = pytest.mark.asyncio

SHA = hashlib.sha256(b"contract").hexdigest()
NOTE = "Qeyd: müqavilə bəndi yoxlandı."


async def _setup(
    db: AsyncSession, *, kind: str, proposed: str | None
) -> tuple[Tenant, ContractReviewItem]:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    contract = CustomerContract(
        company_id=t.company.id, customer_id=t.customer.id, version=1, status="ACTIVE",
        effective_from=dt.date(2026, 1, 1), sha256=SHA, filename="c.pdf",
        content_type="application/pdf", uploaded_by=uuid.uuid4(),
    )  # fmt: skip
    await add(db, contract)
    item = ContractReviewItem(
        company_id=t.company.id, customer_id=t.customer.id, contract_id=contract.id,
        reason="CONFLICT", kind=kind, value="30", status="OPEN", proposed_value=proposed,
    )  # fmt: skip
    await add(db, item)
    return t, item


async def _audit_count(db: AsyncSession, action: str) -> int:
    return int(await db.scalar(select(func.count()).where(AuditEvent.action == action)) or 0)


async def test_accept_then_reopen_round_trip(db: AsyncSession) -> None:
    t, item = await _setup(db, kind="DELIVERY", proposed=None)
    actor = t.user.id
    done = await svc.accept_review(db, actor_id=actor, review_id=item.id, note=NOTE)
    assert (done.status, done.decided_by, done.decision_note) == ("ACCEPTED", actor, NOTE)
    assert await _audit_count(db, "contract_review.accepted") == 1
    with pytest.raises(Conflict):
        await svc.accept_review(db, actor_id=actor, review_id=item.id)
    back = await svc.reopen_review(db, actor_id=actor, review_id=item.id)
    assert (back.status, back.decided_by, back.decided_at) == ("OPEN", None, None)
    assert await _audit_count(db, "contract_review.reopened") == 1


async def test_dismiss_only_open_items(db: AsyncSession) -> None:
    t, item = await _setup(db, kind="PRICE", proposed=None)
    actor = t.user.id
    dismissed = await svc.dismiss_review(db, actor_id=actor, review_id=item.id, note=NOTE)
    assert dismissed.status == "DISMISSED"
    with pytest.raises(Conflict):
        await svc.dismiss_review(db, actor_id=actor, review_id=item.id, note=NOTE)


async def test_payment_term_accept_creates_a_rule_version(db: AsyncSession) -> None:
    t, item = await _setup(db, kind="PAYMENT_TERM_DAYS", proposed="45")
    current = await requirements.latest(db, t.customer.id)
    version = current.version if current else 0
    await svc.accept_review(
        db, actor_id=t.user.id, review_id=item.id, expected_version=version, note=NOTE
    )
    latest = await requirements.latest(db, t.customer.id)
    assert latest is not None and latest.version == version + 1
    assert latest.payment_term_days == 45
    assert await _audit_count(db, "contract_review.accepted") == 1


async def test_stale_version_refuses_and_changes_nothing(db: AsyncSession) -> None:
    t, item = await _setup(db, kind="PAYMENT_TERM_DAYS", proposed="45")
    with pytest.raises(Conflict):
        await svc.accept_review(
            db, actor_id=t.user.id, review_id=item.id, expected_version=99, note=NOTE
        )
    await db.refresh(item)
    assert item.status == "OPEN"
    latest = await requirements.latest(db, t.customer.id)
    assert latest is None or latest.payment_term_days != 45
