"""Package version bump: any material change (document, critical field, order link, rules)
makes the current approval invalid — kept in the audit, the approver is told (CLAUDE.md)."""

import datetime as dt

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.i18n import Msg
from payproof.repositories.models import ApprovalRecord, InvoicePackage
from payproof.services.audit import record
from payproof.services.notifications import notify
from payproof.services.reservation_lifecycle import supersede_stale


async def bump(session: AsyncSession, pkg: InvoicePackage, why: Msg) -> None:
    """`why` is lower case: "təhvil sənədinin yeni versiyası yükləndi". The stored reason and the
    audit stay Azerbaijani; the approver's notification carries both languages."""
    reason = why.az
    pkg.version += 1
    await supersede_stale(session, pkg)  # the old version's reservation no longer counts
    now = dt.datetime.now(dt.UTC)
    approvals = await session.scalars(
        select(ApprovalRecord).where(
            ApprovalRecord.package_id == pkg.id,
            ApprovalRecord.valid.is_(True),
            ApprovalRecord.package_version < pkg.version,
        )
    )
    for a in approvals:
        a.valid, a.invalidated_reason, a.invalidated_at = False, reason, now
        await record(
            session,
            actor_id=None,
            action="approval.invalidated",
            message=f"v{a.package_version} təsdiqi qüvvədən düşdü: {reason}. "
            "Əvvəlki təsdiq auditdə saxlanılır.",
            object_type="approval",
            object_id=a.id,
            package=pkg,
            detail={"approval_version": a.package_version},
        )
        await notify(
            session,
            pkg,
            [a.approver_id],
            Msg(
                f"{pkg.invoice_number or 'Paket'}: {reason}. v{a.package_version} təsdiqi "
                f"etibarsızlaşdı — v{pkg.version} yenidən təsdiq tələb edir.",
                f"{pkg.invoice_number or 'Package'}: {why.en}. The v{a.package_version} approval "
                f"is no longer valid — v{pkg.version} needs approval again.",
            ),
        )
    await session.flush()
