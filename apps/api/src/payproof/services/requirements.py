"""Customer requirement sets: immutable versions, approver only. A new version re-validates
every package of the customer whose current version is not exported — through a version bump,
so the current approval is invalidated (kept in the audit) and the approver told (ADR-0009).

Effective date: the latest version is the one in force (package_reads.rule_sets_in_force), so a
new version applies at once, also when `effective_from` is in the future — `effective_from` is
recorded and shown, not scheduled (B-34b keeps this behaviour; a scheduler is not in scope)."""

import datetime as dt
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput, NotFound
from payproof.core.i18n import Msg
from payproof.domain.requirements import RuleProposal, problems
from payproof.repositories.models import (
    ApprovalRecord,
    Customer,
    ExportRecord,
    InvoicePackage,
    RequirementSet,
)
from payproof.services.audit import record
from payproof.services.validation import revalidate
from payproof.services.versioning import bump

# compared to decide "nothing changed"; effective_from alone is not a new rule set
COMPARED = (
    "require_po",
    "require_delivery",
    "require_signature",
    "tolerance",
    "price_tolerance",
    "payment_term_days",
)
INVALID = Msg("Qayda dəstində yanlış dəyər var.", "The rule set has an invalid value.")


@dataclass(frozen=True)
class NewRules:
    require_po: bool
    require_delivery: bool
    require_signature: bool
    tolerance: Decimal
    effective_from: dt.date
    reason: str
    expected_version: int
    price_tolerance: Decimal | None = None  # R-005; None = exact unit-price match
    payment_term_days: int | None = None

    def proposal(self) -> RuleProposal:
        return RuleProposal(
            self.require_po, self.require_delivery, self.require_signature,
            self.tolerance, self.price_tolerance, self.effective_from,
        )  # fmt: skip


async def latest(session: AsyncSession, customer_id: uuid.UUID) -> RequirementSet | None:
    return await session.scalar(
        select(RequirementSet)
        .where(RequirementSet.customer_id == customer_id)
        .order_by(RequirementSet.version.desc())
        .limit(1)
    )


def check(proposal: RuleProposal, current: RequirementSet | None, reason: str | None) -> None:
    """Field errors (422 details.fields) — shared by create and preview."""
    found = problems(
        proposal, current_from=current.effective_from if current else None, reason=reason
    )
    if found:
        raise InvalidInput(INVALID, {"fields": found})


def affected(customer_id: uuid.UUID) -> Select[InvoicePackage]:
    """Packages a new version re-validates: live, not processing, current version not
    exported (an exported version stays under the rules it was exported with)."""
    exported = select(ExportRecord.id).where(
        ExportRecord.package_id == InvoicePackage.id,
        ExportRecord.package_version == InvoicePackage.version,
    )
    return select(InvoicePackage).where(
        InvoicePackage.customer_id == customer_id,
        InvoicePackage.deleted_at.is_(None),
        InvoicePackage.processing.is_(False),
        ~exported.exists(),
    )


def _exported(pkg: InvoicePackage) -> Select[uuid.UUID]:
    return select(ExportRecord.id).where(
        ExportRecord.package_id == pkg.id, ExportRecord.package_version == pkg.version
    )


def invalidated(package_ids: Select[uuid.UUID]) -> Select[ApprovalRecord]:
    """Approvals a bump of these packages makes invalid (mirrors versioning.bump)."""
    return select(ApprovalRecord).where(
        ApprovalRecord.valid.is_(True),
        ApprovalRecord.package_id.in_(package_ids),
        ApprovalRecord.package_version
        <= select(InvoicePackage.version)
        .where(InvoicePackage.id == ApprovalRecord.package_id)
        .scalar_subquery(),
    )


async def create_rule_set(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    customer_id: uuid.UUID,
    new: NewRules,
    commit: bool = True,  # False: the caller (e.g. a review decision) commits with its own write
) -> RequirementSet:
    customer = await session.scalar(
        select(Customer).where(Customer.id == customer_id).with_for_update()
    )  # one new version at a time per customer
    if customer is None:
        raise NotFound
    current = await latest(session, customer.id)
    version = current.version if current else 0
    if new.expected_version != version:
        raise Conflict(
            Msg(
                f"Qayda dəsti v{version}-ə yenilənib; səhifəni yeniləyin.",
                f"The rule set has been updated to v{version}; refresh the page.",
            ),
            {"current_version": version, "expected_version": new.expected_version},
        )
    check(new.proposal(), current, new.reason)
    if current and all(getattr(current, f) == getattr(new, f) for f in COMPARED):
        raise InvalidInput(
            Msg("Qaydalarda dəyişiklik yoxdur.", "The rules have not changed."),
            {"fields": {"rules": "dəyişməyib"}},
        )
    rs = RequirementSet(
        company_id=customer.company_id, customer_id=customer.id, version=version + 1,
        require_po=new.require_po, require_delivery=new.require_delivery,
        require_signature=new.require_signature, tolerance=new.tolerance,
        price_tolerance=new.price_tolerance, payment_term_days=new.payment_term_days,
        effective_from=new.effective_from, approved_by=actor_id, reason=new.reason.strip(),
    )  # fmt: skip
    session.add(rs)
    await session.flush()
    await record(
        session, actor_id=actor_id, action="requirements.updated",
        message=f"{customer.name}: qayda dəsti v{rs.version} — {rs.reason}",
        object_type="requirement_set", object_id=rs.id,
    )  # fmt: skip
    # customer_insight reads `latest` from here: imported late to avoid the cycle
    from payproof.services.customer_insight import RULES, _diff

    await record(
        session, actor_id=actor_id, action="customer.requirements_approved",
        message=f"{customer.name}: qayda dəsti v{rs.version} təsdiqləndi",
        object_type="customer", object_id=customer.id,
        detail={
            "requirement_set_id": str(rs.id),
            "changes": [c.__dict__ for c in _diff(current, rs, RULES)],
        },
    )  # fmt: skip
    packages = await session.scalars(affected(customer.id).with_for_update())
    why = Msg(f"qayda dəsti v{rs.version} qüvvəyə mindi", f"rule set v{rs.version} came into force")
    for pkg in packages.all():
        # the query's export filter saw its own snapshot: an export committed while we waited
        # for this row's lock is only visible now (B-38b race) — that version stays as it is
        if await session.scalar(_exported(pkg)):
            continue
        await bump(session, pkg, why)
        await record(
            session, actor_id=actor_id, action="requirements.applied",
            message=f"Qayda dəsti v{rs.version} tətbiq edildi; paket v{pkg.version} "
            "yenidən yoxlanılır.",
            object_id=pkg.id, package=pkg,
            detail={"requirement_set_id": str(rs.id), "requirement_set_version": rs.version},
        )  # fmt: skip
        await revalidate(session, pkg)  # once per package
    if commit:
        await session.commit()
    return rs
