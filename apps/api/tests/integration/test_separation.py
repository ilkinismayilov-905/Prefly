"""Maker-checker (B-38b ②): with the policy on, the package's preparer and whoever made a
critical change of its *current* version cannot approve it; another approver can. Off keeps
the old behaviour."""

import datetime as dt
import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Forbidden
from payproof.core.i18n import Msg
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import AuditEvent, InvoicePackage, RequirementSet
from payproof.seed.cli import seed
from payproof.seed.extraction import field_id
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services.approval import approve
from payproof.services.audit import record
from payproof.services.company_policy import set_maker_checker
from payproof.services.corrections import correct_field
from payproof.services.decision_actions import resubmit, return_for_revision
from payproof.services.package_query import load_states
from payproof.services.validation import revalidate
from payproof.services.versioning import bump
from tests.members import add_member

ME = uid("u2")  # the fixtures' approver


async def _setup(db: AsyncSession, *, policy: bool) -> uuid.UUID:
    """Seeded company with a second, uninvolved approver; returns that approver's id."""
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    admin = await add_member(db, "x_admin", "admin")
    other = await add_member(db, "x_approver", "approver")
    await set_maker_checker(db, actor_id=admin, value=policy)
    return other


async def _approve(db: AsyncSession, pkg: str, actor: uuid.UUID) -> bool:
    p = await db.get_one(InvoicePackage, uid(pkg))
    [state] = await load_states(db, [p.id])
    rule_set = await db.get_one(RequirementSet, state.rule_set_id)
    done = await approve(
        db, actor_id=actor, package_id=p.id, expected_version=p.version,
        expected_rule_set_version=rule_set.version,
    )  # fmt: skip
    return done.created


async def _blocked(db: AsyncSession, pkg: str, actor: uuid.UUID) -> list[str]:
    events = await db.scalar(select(func.count()).select_from(AuditEvent))
    with pytest.raises(Forbidden) as denied:
        async with db.begin_nested():
            await _approve(db, pkg, actor)
    assert denied.value.details["reason"] == "SEPARATION_OF_DUTIES"
    assert await db.scalar(select(func.count()).select_from(AuditEvent)) == events
    return list(denied.value.details["involvement"])


async def test_policy_off_keeps_the_preparer_able_to_approve(db: AsyncSession) -> None:
    await _setup(db, policy=False)
    (await db.get_one(InvoicePackage, uid("pkg_1038"))).owner_id = ME
    assert await _approve(db, "pkg_1038", ME)


async def test_preparer_is_blocked_another_approver_is_not(db: AsyncSession) -> None:
    other = await _setup(db, policy=True)
    (await db.get_one(InvoicePackage, uid("pkg_1038"))).owner_id = ME
    await db.flush()
    assert await _blocked(db, "pkg_1038", ME) == ["PREPARER"]
    assert await _approve(db, "pkg_1038", other)


async def test_uninvolved_approver_is_not_affected(db: AsyncSession) -> None:
    await _setup(db, policy=True)  # pkg_1038 is u1's; u2 never touched it
    assert await _approve(db, "pkg_1038", ME)


async def test_critical_field_correction_of_the_current_version_blocks(db: AsyncSession) -> None:
    other = await _setup(db, policy=True)
    await correct_field(
        db, actor_id=ME, field_id=field_id("pkg_1047", "invoice.po_ref"), value="PO-397",
        reason="Skanda PO mənbəyə baxaraq təsdiqləndi", expected_version=1,
    )  # fmt: skip
    assert await _blocked(db, "pkg_1047", ME) == ["CRITICAL_CHANGE"]
    assert await _approve(db, "pkg_1047", other)


async def test_a_change_of_an_older_version_does_not_block(db: AsyncSession) -> None:
    await _setup(db, policy=True)
    pkg = await db.get_one(InvoicePackage, uid("pkg_1038"))
    await record(
        db, actor_id=ME, action="field.corrected", message="v1 düzəliş (sintetik)", package=pkg
    )
    await bump(db, pkg, Msg("sintetik dəyişiklik", "synthetic change"))  # v2 by someone else
    await revalidate(db, pkg)
    assert await _approve(db, "pkg_1038", ME)


async def test_resubmitting_after_a_return_blocks_the_resubmitter(db: AsyncSession) -> None:
    other = await _setup(db, policy=True)
    await return_for_revision(
        db, actor_id=other, package_id=uid("pkg_1038"), expected_version=1,
        expected_rule_set_version=2, reason="Təhvil aktı imzasızdır", responsible_id=ME,
        required_work="İmzalı aktı yükləyin",
        due_date=dt.datetime.now(dt.UTC).date() + dt.timedelta(days=3),
    )  # fmt: skip
    await resubmit(db, actor_id=ME, package_id=uid("pkg_1038"), expected_version=1)
    assert await _blocked(db, "pkg_1038", ME) == ["CRITICAL_CHANGE"]
    assert await _approve(db, "pkg_1038", other)


async def test_package_creator_counts_as_preparer(db: AsyncSession) -> None:
    await _setup(db, policy=True)
    pkg = await db.get_one(InvoicePackage, uid("pkg_1038"))
    await record(db, actor_id=ME, action="package.created", message="sintetik", package=pkg)
    assert await _blocked(db, "pkg_1038", ME) == ["PREPARER"]
