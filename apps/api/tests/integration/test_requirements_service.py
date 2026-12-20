import datetime as dt
import uuid
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    ApprovalRecord,
    AuditEvent,
    InvoicePackage,
    Notification,
    RequirementSet,
    ValidationRun,
)
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services import customer_insight
from payproof.services.package_query import load_states
from payproof.services.requirements import NewRules, create_rule_set


def _rules(signature: bool = True, version: int = 1, **over: Any) -> NewRules:
    fields: dict[str, Any] = {
        "require_po": True, "require_delivery": True, "require_signature": signature,
        "tolerance": Decimal("0.01"), "effective_from": dt.date(2026, 12, 1),
        "reason": "Müştəri dekabrdan imzalı təhvil aktı tələb edir.", "expected_version": version,
    }  # fmt: skip
    return NewRules(**{**fields, **over})


async def _counts(db: AsyncSession) -> dict[str, int]:
    tables = (AuditEvent, ValidationRun, RequirementSet, Notification)
    out = {t.__name__: await db.scalar(select(func.count()).select_from(t)) or 0 for t in tables}
    out["valid_approvals"] = (
        await db.scalar(select(func.count()).where(ApprovalRecord.valid.is_(True))) or 0
    )
    return out


async def _versions(db: AsyncSession) -> dict[uuid.UUID, int]:
    db.expire_all()
    return dict((await db.execute(select(InvoicePackage.id, InvoicePackage.version))).all())


async def _r005(db: AsyncSession, package: str) -> str:
    [state] = await load_states(db, [uid(package)])
    return next(c.outcome.value for c in state.checks if c.rule_id == "R-005")


async def test_new_rule_set_bumps_unexported_packages_adr_0009(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    c2 = uid("c2")
    exported_before = (await db.get_one(InvoicePackage, uid("pkg_1031"))).version

    rs = await create_rule_set(db, actor_id=uid("u2"), customer_id=c2, new=_rules())

    assert rs.version == 2
    [inv_1035] = await load_states(db, [uid("pkg_1035")])
    assert (inv_1035.package.version, inv_1035.status.value) == (2, "NEEDS_REVIEW")
    approval = await db.scalar(
        select(ApprovalRecord).where(ApprovalRecord.package_id == uid("pkg_1035"))
    )
    assert approval is not None and not approval.valid
    assert approval.invalidated_reason == "qayda dəsti v2 qüvvəyə mindi"
    invalidated = await db.scalar(
        select(AuditEvent)
        .where(
            AuditEvent.package_id == uid("pkg_1035"), AuditEvent.action == "approval.invalidated"
        )
        .order_by(AuditEvent.created_at.desc())
    )
    assert invalidated is not None  # the old approval stays in the audit
    note = await db.scalar(
        select(Notification)
        .where(
            Notification.package_id == uid("pkg_1035"), Notification.user_id == approval.approver_id
        )
        .order_by(Notification.created_at.desc())
    )
    assert note is not None and "qayda dəsti v2" in note.text
    [inv_1031] = await load_states(db, [uid("pkg_1031")])  # exported: untouched
    assert (inv_1031.package.version, inv_1031.status.value) == (exported_before, "EXPORTED")


async def test_duplicate_acceptance_creates_one_version(db: AsyncSession) -> None:
    # B-44b ③: a repeated accept with the same expected_version must not add a second version
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    c2 = uid("c2")
    first = await create_rule_set(db, actor_id=uid("u2"), customer_id=c2, new=_rules())
    before = await db.scalar(select(func.count()).select_from(RequirementSet))

    with pytest.raises(Conflict):
        await create_rule_set(db, actor_id=uid("u2"), customer_id=c2, new=_rules())

    assert first.version == 2
    assert await db.scalar(select(func.count()).select_from(RequirementSet)) == before


async def test_stale_or_unchanged_rules_are_refused(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    with pytest.raises(Conflict):
        await create_rule_set(db, actor_id=uid("u2"), customer_id=uid("c2"), new=_rules(version=5))
    with pytest.raises(InvalidInput, match="dəyişiklik yoxdur"):
        await create_rule_set(
            db, actor_id=uid("u2"), customer_id=uid("c2"), new=_rules(signature=False)
        )


# --- B-34b ---


async def test_price_tolerance_is_stored_and_applied_by_r005(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    assert await _r005(db, "pkg_1044") == "FAIL"  # KY-10: 110.00 vs 100.00 = 10 %
    new = _rules(version=2, price_tolerance=Decimal("0.10"))
    rs = await create_rule_set(db, actor_id=uid("u2"), customer_id=uid("c1"), new=new)
    assert (rs.version, rs.price_tolerance) == (3, Decimal("0.10"))
    assert await _r005(db, "pkg_1044") == "PASS"  # 10.00 <= 100.00 × 0.10
    # nothing changed now that the price tolerance is part of the comparison
    with pytest.raises(InvalidInput, match="dəyişiklik yoxdur"):
        same = _rules(version=3, price_tolerance=Decimal("0.10"))
        await create_rule_set(db, actor_id=uid("u2"), customer_id=uid("c1"), new=same)


@pytest.mark.parametrize(
    ("over", "field"),
    [
        ({"require_delivery": None}, "require_delivery"),
        ({"tolerance": Decimal("1.50")}, "tolerance"),
        ({"price_tolerance": Decimal("0.005")}, "price_tolerance"),
        ({"effective_from": dt.date(2026, 8, 14)}, "effective_from"),  # c2 v1: 2026-08-15
        ({"reason": "   qısa səb   "}, "reason"),  # 8 characters once trimmed
    ],
)
async def test_invalid_proposal_names_the_field_and_changes_nothing(
    db: AsyncSession, over: dict[str, Any], field: str
) -> None:
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    before, versions = await _counts(db), await _versions(db)
    with pytest.raises(InvalidInput) as create_err:
        await create_rule_set(db, actor_id=uid("u2"), customer_id=uid("c2"), new=_rules(**over))
    assert list(create_err.value.details["fields"]) == [field]
    if field != "reason":  # preview has no reason
        with pytest.raises(InvalidInput) as preview_err:
            await customer_insight.preview(db, uid("c2"), _rules(**over).proposal())
        assert preview_err.value.details["fields"] == create_err.value.details["fields"]
    assert (await _counts(db), await _versions(db)) == (before, versions)


@pytest.mark.parametrize("customer", ["c1", "c2"])
async def test_preview_counts_equal_the_real_effect(db: AsyncSession, customer: str) -> None:
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    current = 2 if customer == "c1" else 1
    new = _rules(signature=False, version=current, price_tolerance=Decimal("0.05"))
    before, versions = await _counts(db), await _versions(db)
    p = await customer_insight.preview(db, uid(customer), new.proposal())
    assert (await _counts(db), await _versions(db)) == (before, versions)  # wrote nothing
    assert {"field": "price_tolerance", "before": None, "after": "0.05"} in [
        c.__dict__ for c in p.changes
    ]

    await create_rule_set(db, actor_id=uid("u2"), customer_id=uid(customer), new=new)
    after, bumped_versions = await _counts(db), await _versions(db)
    bumped = [k for k, v in bumped_versions.items() if v != versions[k]]
    assert all(bumped_versions[k] == versions[k] + 1 for k in bumped)  # once each
    assert p.affected_packages == len(bumped) > 0
    assert p.approvals_invalidated == before["valid_approvals"] - after["valid_approvals"]
    if customer == "c2":
        assert p.approvals_invalidated == 1  # INV-1035
        assert uid("pkg_1031") not in bumped  # exported
    applied = await db.scalars(
        select(AuditEvent.package_id).where(AuditEvent.action == "requirements.applied")
    )
    assert sorted(applied.all(), key=str) == sorted(bumped, key=str)  # one per package
    runs = await db.scalars(
        select(ValidationRun.package_id).where(ValidationRun.package_id.in_(bumped))
        .where(ValidationRun.package_version == InvoicePackage.version)
        .join(InvoicePackage, InvoicePackage.id == ValidationRun.package_id)
    )  # fmt: skip
    found = runs.all()
    assert len(found) == len(set(found))  # re-validated at most once per new version


async def test_customer_audit_event_feeds_history_once(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    new = _rules(signature=False, price_tolerance=Decimal("0.02"))
    rs = await create_rule_set(db, actor_id=uid("u2"), customer_id=uid("c2"), new=new)
    events = (
        await db.scalars(
            select(AuditEvent).where(AuditEvent.action == "customer.requirements_approved")
        )
    ).all()
    assert [(e.object_type, e.object_id, e.actor_id) for e in events] == [
        ("customer", uid("c2"), uid("u2"))
    ]
    assert events[0].detail["requirement_set_id"] == str(rs.id)
    items = await customer_insight.history(db, uid("c2"))
    approved = [i for i in items if i.action == "requirements_approved"]
    assert len(approved) == 2  # seeded v1 (derived) + v2 (audit), not v2 twice
    [v2] = [i for i in approved if i.id == events[0].id]  # one transaction: same timestamps
    assert v2.actor_id == uid("u2")
    assert {"field": "price_tolerance", "before": None, "after": "0.02"} in [
        c.__dict__ for c in v2.changes
    ]


async def test_retry_and_future_date(db: AsyncSession) -> None:
    """A retry with the same expected_version is a 409 and applies nothing twice. A future
    effective_from is recorded but, as before B-34b, the newest version is in force at once."""
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    new = _rules(effective_from=dt.date(2030, 1, 1))
    await create_rule_set(db, actor_id=uid("u2"), customer_id=uid("c2"), new=new)
    [pkg] = await load_states(db, [uid("pkg_1035")])
    assert pkg.package.version == 2  # applied now
    before, versions = await _counts(db), await _versions(db)
    with pytest.raises(Conflict):
        await create_rule_set(db, actor_id=uid("u2"), customer_id=uid("c2"), new=new)
    assert (await _counts(db), await _versions(db)) == (before, versions)
