"""Maker-checker (B-38b): who is "involved" in the package's current version.

PREPARER — the package owner, or whoever created it. CRITICAL_CHANGE — whoever, on the
current version, corrected a critical field, changed the order link, uploaded a document or
recorded the signature review; or resubmitted the package (that audit event carries the
version *before* its bump, so it counts when it made the current one). System actions
(extraction, re-validation, exact-ID links) have no actor and never count. A customer's
rule set change is not package preparation and does not count either.
"""

import uuid

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Forbidden
from payproof.core.i18n import Msg
from payproof.repositories.models import AuditEvent, InvoicePackage
from payproof.services.company_policy import maker_checker_on

CRITICAL = (
    "field.corrected",
    "link.confirmed",
    "link.order_added",
    "link.order_removed",
    "document.uploaded",
    "signature.reviewed",
)
SEPARATION = Msg(
    "Ayrılıq siyasəti — hazırladığınız və ya dəyişdiyiniz paketi başqa təsdiqçi təsdiqləməlidir.",
    "Separation of duties — another approver must approve a package you prepared or changed.",
)


async def involvement(session: AsyncSession, pkg: InvoicePackage, actor_id: uuid.UUID) -> list[str]:
    mine = select(AuditEvent.action).where(
        AuditEvent.package_id == pkg.id, AuditEvent.actor_id == actor_id
    )
    created = await session.scalar(mine.where(AuditEvent.action == "package.created").limit(1))
    changed = await session.scalar(
        mine.where(
            or_(
                and_(AuditEvent.package_version == pkg.version, AuditEvent.action.in_(CRITICAL)),
                and_(
                    AuditEvent.package_version == pkg.version - 1,
                    AuditEvent.action == "decision.resubmitted",
                ),
            )
        ).limit(1)
    )
    out = ["PREPARER"] if pkg.owner_id == actor_id or created else []
    return out + (["CRITICAL_CHANGE"] if changed else [])


async def check_separation(session: AsyncSession, pkg: InvoicePackage, actor_id: uuid.UUID) -> None:
    """403 when the company's policy is on and the approver is involved. Call under the
    package lock; reads the policy under the company share lock."""
    if not await maker_checker_on(session):
        return
    if why := await involvement(session, pkg, actor_id):
        raise Forbidden(SEPARATION, {"reason": "SEPARATION_OF_DUTIES", "involvement": why})
