"""Decision journal (B-38a) on the seeded demo company: one effective decision per version,
an open return survives automatic re-validation, a reject blocks approval and export."""

import datetime as dt
import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput, PackageNotReady
from payproof.core.i18n import Msg
from payproof.domain.enums import PackageStatus
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    AuditEvent,
    InvoicePackage,
    PackageDecision,
    RequirementSet,
)
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services import decision_actions
from payproof.services import reservation_lifecycle as lifecycle
from payproof.services.approval import approve
from payproof.services.decision_actions import reject, resubmit, return_for_revision
from payproof.services.decisions import Decided, journal
from payproof.services.export import export
from payproof.services.package_query import load_states
from payproof.services.validation import revalidate
from payproof.services.versioning import bump
from payproof.storage.s3 import get_storage
from tests.integration.factories import Tenant

TODAY = dt.date(2026, 12, 19)
PKG = "pkg_1038"  # READY_FOR_APPROVAL, v1, rule set v2


@pytest.fixture
async def demo(db: AsyncSession) -> AsyncSession:
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    return db


async def _status(db: AsyncSession, pkg: str = PKG) -> PackageStatus:
    [state] = await load_states(db, [uid(pkg)])
    return state.status


async def _return(db: AsyncSession, version: int = 1, **over: object) -> Decided:
    args: dict[str, object] = {
        "actor_id": uid("u2"), "package_id": uid(PKG), "expected_version": version,
        "expected_rule_set_version": 2, "reason": "Təhvil aktı imzasızdır",
        "responsible_id": uid("u1"), "required_work": "İmzalı aktı yükləyin",
        "due_date": TODAY + dt.timedelta(days=3), "today": TODAY,
    }  # fmt: skip
    args.update(over)
    return await return_for_revision(db, **args)  # type: ignore[arg-type]


async def _reject(db: AsyncSession, pkg: str = PKG, version: int = 1) -> Decided:
    [state] = await load_states(db, [uid(pkg)])
    rs = await db.get_one(RequirementSet, state.rule_set_id)
    return await reject(
        db, actor_id=uid("u2"), package_id=uid(pkg), expected_version=version,
        expected_rule_set_version=rs.version, reason="Faktura bu müştəriyə aid deyil",
    )  # fmt: skip


async def _approve(db: AsyncSession, version: int = 1) -> None:
    await approve(
        db, actor_id=uid("u2"), package_id=uid(PKG), expected_version=version,
        expected_rule_set_version=2,
    )  # fmt: skip


async def _audits(db: AsyncSession, action: str) -> int:
    q = select(func.count()).select_from(AuditEvent).where(AuditEvent.action == action)
    return int(await db.scalar(q) or 0)


async def test_return_is_one_decision_per_version_and_idempotent(demo: AsyncSession) -> None:
    first = await _return(demo)
    assert first.created and await _status(demo) is PackageStatus.NEEDS_FIX
    again = await _return(demo, reason="Başqa səbəb yazıldı")
    assert not again.created and again.decision.id == first.decision.id
    assert await _audits(demo, "decision.returned") == 1  # the replay writes nothing
    with pytest.raises(PackageNotReady) as other:
        await _reject(demo)
    assert other.value.details["decision"] == "RETURN_FOR_REVISION"
    with pytest.raises(PackageNotReady):
        await _approve(demo)


async def test_automatic_revalidation_never_closes_a_return(demo: AsyncSession) -> None:
    await _return(demo)
    pkg = await demo.get_one(InvoicePackage, uid(PKG))
    await bump(demo, pkg, Msg("qayda dəsti yeniləndi", "rules changed"))  # e.g. a rule change
    await revalidate(demo, pkg)
    assert await _status(demo) is PackageStatus.NEEDS_FIX
    await resubmit(demo, actor_id=uid("u1"), package_id=pkg.id, expected_version=2)
    assert pkg.version == 3
    assert await _status(demo) is PackageStatus.READY_FOR_APPROVAL
    await _approve(demo, version=3)
    kinds = [(e.kind, e.package_version) for e in await journal(demo, pkg.id)]
    assert kinds == [("RETURN_FOR_REVISION", 1), ("RESUBMIT", 2), ("APPROVE", 3)]


async def test_resubmit_needs_an_open_return_and_the_current_version(demo: AsyncSession) -> None:
    with pytest.raises(PackageNotReady):
        await resubmit(demo, actor_id=uid("u1"), package_id=uid(PKG), expected_version=1)
    await _return(demo)
    with pytest.raises(Conflict):
        await resubmit(demo, actor_id=uid("u1"), package_id=uid(PKG), expected_version=2)


async def test_reject_blocks_approval_and_export_and_releases_the_reservation(
    demo: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Release semantics themselves: test_reservation_lifecycle."""
    released: list[uuid.UUID] = []

    async def spy(session: AsyncSession, pkg: InvoicePackage) -> int:
        released.append(pkg.id)
        return await lifecycle.release(session, pkg)

    monkeypatch.setattr(decision_actions, "release", spy)
    pkg = await demo.get_one(InvoicePackage, uid(PKG))
    done = await _reject(demo)
    again = await _reject(demo)
    assert done.created and not again.created
    assert released == [pkg.id]  # once: the replay releases nothing
    assert await _status(demo) is PackageStatus.NEEDS_FIX
    await revalidate(demo, pkg)  # re-validation does not lift the reject either
    assert await _status(demo) is PackageStatus.NEEDS_FIX
    with pytest.raises(PackageNotReady):
        await _approve(demo)
    with pytest.raises(PackageNotReady):
        await export(
            demo, get_storage(), actor_id=uid("u2"), package_id=pkg.id, expected_version=1,
            expected_rule_set_version=2, version_ids=[],
        )  # fmt: skip


async def test_an_approved_version_cannot_be_rejected(demo: AsyncSession) -> None:
    with pytest.raises(PackageNotReady) as err:  # seeded approval, no journal entry
        await _reject(demo, "pkg_1035")
    assert err.value.details["decision"] == "APPROVE"
    await _approve(demo)
    with pytest.raises(PackageNotReady):
        await _reject(demo)


async def test_stale_version_and_invalid_input(a: Tenant, demo: AsyncSession) -> None:
    with pytest.raises(Conflict):
        await _return(demo, version=2)
    with pytest.raises(InvalidInput, match="5"):
        await _return(demo, reason="  ab  ")
    with pytest.raises(InvalidInput) as past:
        await _return(demo, due_date=TODAY - dt.timedelta(days=1))
    assert "due_date" in past.value.details["fields"]
    for who in (a.user.id, uuid.uuid4()):  # another company's user, nobody
        with pytest.raises(InvalidInput) as err:
            await _return(demo, responsible_id=who)
        assert "responsible_user_id" in err.value.details["fields"]
    assert await journal(demo, uid(PKG)) == []


async def test_the_database_keeps_one_decision_per_version(demo: AsyncSession) -> None:
    """Backstop of the row lock: a second decision row on the same version is refused."""
    done = await _return(demo)
    d = done.decision
    second = PackageDecision(
        company_id=d.company_id, package_id=d.package_id, package_version=d.package_version,
        requirement_set_id=d.requirement_set_id, kind="REJECT", actor_id=d.actor_id,
        reason="Paralel rədd cəhdi",
    )  # fmt: skip
    with pytest.raises(IntegrityError, match="uq_package_decisions_effective"):
        async with demo.begin_nested():
            demo.add(second)
            await demo.flush()


async def test_the_journal_is_append_only(demo: AsyncSession) -> None:
    done = await _return(demo)
    for sql in ("UPDATE package_decisions SET reason = 'dəyişdi'", "DELETE FROM package_decisions"):
        with pytest.raises(DBAPIError, match="append-only"):
            async with demo.begin_nested():
                await demo.execute(text(f"{sql} WHERE id = :id"), {"id": done.decision.id})
    assert (await demo.get_one(PackageDecision, done.decision.id)).reason == done.decision.reason
