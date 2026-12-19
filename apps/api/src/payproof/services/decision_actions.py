"""Approver decisions besides approval (B-38a): return for revision, reject; and the operator's
resubmission. See `services.decisions` for the check order and the locking."""

import datetime as dt
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, PackageNotReady, stale_package
from payproof.core.i18n import Msg
from payproof.domain.decisions import DecisionKind, DueDateInPast, check_due_date
from payproof.repositories.models import PackageDecision
from payproof.services.audit import record
from payproof.services.decisions import (
    Decided,
    bad,
    bound,
    decided,
    is_member,
    journal,
    not_ready,
    open_return,
    text_field,
)
from payproof.services.linking import locked_package
from payproof.services.notifications import notify
from payproof.services.package_query import load_states
from payproof.services.reservation_lifecycle import release
from payproof.services.validation import revalidate
from payproof.services.versioning import bump

K = DecisionKind


async def return_for_revision(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    package_id: uuid.UUID,
    expected_version: int,
    expected_rule_set_version: int,
    reason: str,
    responsible_id: uuid.UUID,
    required_work: str,
    due_date: dt.date,
    today: dt.date | None = None,
) -> Decided:
    reason = text_field(reason, "reason")
    required_work = text_field(required_work, "required_work")
    try:
        check_due_date(due_date, today=today or dt.datetime.now(dt.UTC).date())
    except DueDateInPast:
        raise bad(
            Msg("Son tarix keçmişdə ola bilməz.", "The due date cannot be in the past."),
            "due_date",
        ) from None
    if not await is_member(session, responsible_id):  # active member of the caller's company
        raise bad(
            Msg("Məsul şəxs bu şirkətin üzvü deyil.", "The responsible person is not a member."),
            "responsible_user_id",
        )
    b = await bound(session, package_id, expected_version, expected_rule_set_version)
    entries = await journal(session, b.pkg.id)
    if done := decided(b, entries, K.RETURN_FOR_REVISION):
        return done
    if open_return(entries, b.pkg.version):
        raise not_ready(
            b, Msg("Paket artıq düzəlişə qaytarılıb.", "The package is already returned.")
        )
    decision = PackageDecision(
        company_id=b.pkg.company_id, package_id=b.pkg.id, package_version=b.pkg.version,
        requirement_set_id=b.rule_set.id, kind=K.RETURN_FOR_REVISION.value, actor_id=actor_id,
        reason=reason, required_work=required_work, responsible_id=responsible_id,
        due_date=due_date,
    )  # fmt: skip
    session.add(decision)
    await session.flush()
    await record(
        session, actor_id=actor_id, action="decision.returned",
        message=f"v{b.pkg.version} düzəlişə qaytarıldı: {reason}. Son tarix {due_date}.",
        object_type="decision", object_id=decision.id, package=b.pkg,
        detail={"responsible_id": str(responsible_id), "due_date": due_date.isoformat()},
    )  # fmt: skip
    if responsible_id != actor_id:
        await notify(
            session,
            b.pkg,
            [responsible_id],
            Msg(
                f"{b.pkg.invoice_number} düzəlişə qaytarıldı: {reason}",
                f"{b.pkg.invoice_number} was returned for revision: {reason}",
            ),
        )
    return Decided(decision, created=True)


async def reject(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    package_id: uuid.UUID,
    expected_version: int,
    expected_rule_set_version: int,
    reason: str,
) -> Decided:
    """Blocks approval and export of this version and gives its reservation back."""
    reason = text_field(reason, "reason")
    b = await bound(session, package_id, expected_version, expected_rule_set_version)
    if done := decided(b, await journal(session, b.pkg.id), K.REJECT):
        return done
    decision = PackageDecision(
        company_id=b.pkg.company_id, package_id=b.pkg.id, package_version=b.pkg.version,
        requirement_set_id=b.rule_set.id, kind=K.REJECT.value, actor_id=actor_id, reason=reason,
    )  # fmt: skip
    session.add(decision)
    await session.flush()
    released = await release(session, b.pkg)
    await record(
        session, actor_id=actor_id, action="decision.rejected",
        message=f"v{b.pkg.version} rədd edildi: {reason}. Bu versiya təsdiqlənmir, ixrac edilmir.",
        object_type="decision", object_id=decision.id, package=b.pkg,
        detail={"released_allocations": released},
    )  # fmt: skip
    if b.pkg.owner_id != actor_id:
        await notify(
            session,
            b.pkg,
            [b.pkg.owner_id],
            Msg(
                f"{b.pkg.invoice_number} v{b.pkg.version} rədd edildi: {reason}",
                f"{b.pkg.invoice_number} v{b.pkg.version} was rejected: {reason}",
            ),
        )
    return Decided(decision, created=True)


async def resubmit(
    session: AsyncSession, *, actor_id: uuid.UUID, package_id: uuid.UUID, expected_version: int
) -> PackageDecision:
    """The operator hands a returned package back: a new version, re-validated. Only this
    closes a return — re-validation alone never does."""
    pkg = await locked_package(session, package_id)
    if expected_version != pkg.version:
        raise Conflict(
            stale_package(pkg.version),
            {"current_version": pkg.version, "expected_version": expected_version},
        )
    [state] = await load_states(session, [pkg.id])
    returned = open_return(await journal(session, pkg.id), pkg.version)
    if returned is None:
        raise PackageNotReady(
            Msg("Paket düzəlişə qaytarılmayıb.", "The package has not been returned."),
            {"status": state.status.value},
        )
    entry = PackageDecision(
        company_id=pkg.company_id, package_id=pkg.id, package_version=pkg.version,
        requirement_set_id=state.rule_set_id, kind=K.RESUBMIT.value, actor_id=actor_id,
    )  # fmt: skip
    session.add(entry)
    await session.flush()
    await record(
        session, actor_id=actor_id, action="decision.resubmitted",
        message=f"v{pkg.version} düzəlişdən sonra yenidən təqdim edildi.",
        object_type="decision", object_id=entry.id, package=pkg,
        detail={"return_id": str(returned.id)},
    )  # fmt: skip
    await bump(session, pkg, Msg("düzəlişdən sonra yenidən təqdim edildi", "resubmitted"))
    await revalidate(session, pkg)
    if returned.actor_id != actor_id:
        await notify(
            session,
            pkg,
            [returned.actor_id],
            Msg(
                f"{pkg.invoice_number} düzəlişdən sonra yenidən təqdim edildi (v{pkg.version}).",
                f"{pkg.invoice_number} was resubmitted after revision (v{pkg.version}).",
            ),
        )
    return entry
