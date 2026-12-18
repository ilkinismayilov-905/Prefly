"""What happens to a package's reservation (B-37c), each step idempotent:

- new package version → `supersede_stale` (from `versioning.bump`); the next `reserve` of the
  new version links each old row to its replacement;
- decision reject / package cancel → `release` (cancel: `package_delete`);
- approval → `finalize`: the current version's rows are re-checked under the same ordered
  line locks as `reserve`; nothing is written when they still fit.

Released and superseded rows stay as history and never count (`domain.allocations.counts`).
The caller holds the package row lock and audits its own action.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.domain.allocations import AllocationStatus
from payproof.repositories.models import Allocation, InvoicePackage
from payproof.services.reservations import Refused, Reserved, Wanted, reserve


async def _active(session: AsyncSession, pkg: InvoicePackage) -> list[Allocation]:
    q = select(Allocation).where(
        Allocation.package_id == pkg.id, Allocation.status == AllocationStatus.ACTIVE.value
    )
    return list(await session.scalars(q))


async def supersede_stale(session: AsyncSession, pkg: InvoicePackage) -> int:
    """Rows of older package versions no longer reserve anything; returns how many changed."""
    stale = [a for a in await _active(session, pkg) if a.package_version < pkg.version]
    for a in stale:
        a.status = AllocationStatus.SUPERSEDED.value
    await session.flush()
    return len(stale)


async def release(session: AsyncSession, pkg: InvoicePackage) -> int:
    """Reject or cancel: the package gives back everything it reserved."""
    active = await _active(session, pkg)
    for a in active:
        a.status = AllocationStatus.RELEASED.value
    await session.flush()
    return len(active)


async def finalize(session: AsyncSession, pkg: InvoicePackage) -> Reserved | Refused:
    """Approval: the current version's reservation must still fit, checked under the locks."""
    wanted = [
        Wanted(a.order_line_id, a.invoice_line_id, a.delivery_line_id, a.qty)
        for a in await _active(session, pkg)
        if a.package_version == pkg.version
    ]
    return await reserve(session, pkg, wanted)
