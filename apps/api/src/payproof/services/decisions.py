"""Decision journal (B-38a, `domain.decisions`): shared checks and the history read.

Every decision runs under the package row lock (`locked_package`): parallel deciders queue up
and the second one finds the first one's decision; `uq_package_decisions_effective` is the
backstop. Check order: 403 (route) → 422 input → 409 VERSION_CONFLICT → 200 the same decision
of this version (idempotent, no new audit) → 409 PACKAGE_NOT_READY → 200 new.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput, PackageNotReady, stale_package
from payproof.core.i18n import Msg, tr
from payproof.domain.decisions import DECISIONS, MIN_REASON, DecisionEntry, DecisionKind, hold
from payproof.domain.enums import PackageStatus
from payproof.repositories.base import TENANT_KEY
from payproof.repositories.models import (
    InvoicePackage,
    Membership,
    PackageDecision,
    RequirementSet,
)
from payproof.services.linking import locked_package
from payproof.services.package_query import PackageState, load_states

K = DecisionKind
APPROVED = (PackageStatus.APPROVED_READY, PackageStatus.EXPORTED)


@dataclass(frozen=True)
class Bound:
    pkg: InvoicePackage
    state: PackageState
    rule_set: RequirementSet


@dataclass(frozen=True)
class Decided:
    decision: PackageDecision
    created: bool


async def bound(
    session: AsyncSession, package_id: uuid.UUID, expected_version: int, expected_rs: int
) -> Bound:
    """Lock the package; 409 unless the caller saw the current version and rule set."""
    pkg = await locked_package(session, package_id)
    [state] = await load_states(session, [pkg.id])
    rs = await session.get(RequirementSet, state.rule_set_id) if state.rule_set_id else None
    current_rs = rs.version if rs else None
    if expected_version != pkg.version or expected_rs != current_rs:
        raise Conflict(
            stale_package(pkg.version),
            {
                "current_version": pkg.version,
                "expected_version": expected_version,
                "current_requirement_set_version": current_rs,
                "expected_requirement_set_version": expected_rs,
            },
        )
    assert rs is not None  # noqa: S101 — matched the expected version above
    return Bound(pkg, state, rs)


async def journal(session: AsyncSession, package_id: uuid.UUID) -> list[PackageDecision]:
    """The package's entries in the order they were made (tenant-guarded session)."""
    q = select(PackageDecision).where(PackageDecision.package_id == package_id)
    return list(await session.scalars(q.order_by(PackageDecision.seq)))


def bad(message: Msg, field: str) -> InvalidInput:
    return InvalidInput(message, {"fields": {field: tr(message)}})


def text_field(value: str, field: str) -> str:
    value = value.strip()
    if len(value) < MIN_REASON:
        raise bad(
            Msg(
                f"Ən azı {MIN_REASON} simvol daxil edin.",
                f"Enter at least {MIN_REASON} characters.",
            ),
            field,
        )
    return value


def not_ready(b: Bound, message: Msg, **details: object) -> PackageNotReady:
    return PackageNotReady(message, {"status": b.state.status.value, **details})


def decided(b: Bound, entries: list[PackageDecision], kind: DecisionKind) -> Decided | None:
    """The decision already made on this version: the same one is returned, another one wins.
    A valid approval without a journal entry (seeded before B-38a) counts as APPROVE."""
    made = next(
        (e for e in entries if e.package_version == b.pkg.version and e.kind in DECISIONS), None
    )
    if made is not None and made.kind == kind:
        return Decided(made, created=False)  # no new audit event
    winner = made.kind if made else (K.APPROVE.value if b.state.status in APPROVED else None)
    if winner is not None:
        raise not_ready(
            b,
            Msg(
                f"v{b.pkg.version} üçün artıq qərar verilib.",
                f"A decision has already been made on v{b.pkg.version}.",
            ),
            decision=winner,
        )
    if b.pkg.processing:
        raise not_ready(b, Msg("Paket hələ emal olunur.", "The package is still processing."))
    return None


def open_return(entries: list[PackageDecision], version: int) -> PackageDecision | None:
    returned, _ = hold(
        [DecisionEntry(K(e.kind), e.package_version) for e in entries], current_version=version
    )
    if not returned:
        return None
    return next(e for e in reversed(entries) if e.kind == K.RETURN_FOR_REVISION)


async def is_member(session: AsyncSession, user_id: uuid.UUID) -> bool:
    q = select(Membership.id).where(
        Membership.user_id == user_id,
        Membership.company_id == session.info[TENANT_KEY],
        Membership.active.is_(True),
    )
    return await session.scalar(q) is not None
