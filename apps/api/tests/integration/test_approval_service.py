import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, PackageNotReady
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    Allocation,
    ApprovalRecord,
    Document,
    DocumentVersion,
    ExtractedInvoice,
    ExtractedInvoiceLine,
    InvoicePackage,
    OrderLine,
)
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services.approval import Approved, approve


async def test_check_order(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, COMPANY_ID)

    async def go(pkg: str, version: int = 1, rules: int = 2) -> Approved:
        return await approve(
            db, actor_id=uid("u2"), package_id=uid(pkg), expected_version=version,
            expected_rule_set_version=rules,
        )  # fmt: skip

    with pytest.raises(Conflict, match="v1"):
        await go("pkg_1038", version=2)  # stale version before anything else
    with pytest.raises(PackageNotReady):
        await go("pkg_1042")
    first = await go("pkg_1038")
    second = await go("pkg_1038")
    assert first.created and not second.created
    assert first.approval.id == second.approval.id


async def test_reservation_that_no_longer_fits_blocks_approval(db: AsyncSession) -> None:
    """S-37: `finalize` runs under the approval; refused quantities are PACKAGE_NOT_READY
    (no new error code) and nothing is approved."""
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    pkg = await db.get_one(InvoicePackage, uid("pkg_1038"))
    invoice_line = await db.scalar(
        select(ExtractedInvoiceLine)
        .join(ExtractedInvoice, ExtractedInvoice.id == ExtractedInvoiceLine.extracted_invoice_id)
        .join(DocumentVersion, DocumentVersion.id == ExtractedInvoice.document_version_id)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(Document.package_id == pkg.id)
        .order_by(DocumentVersion.version_no.desc())
        .limit(1)
    )
    assert invoice_line is not None
    order_line = await db.scalar(
        select(OrderLine).where(
            OrderLine.order_id == pkg.order_id, OrderLine.product_code == invoice_line.product_code
        )
    )
    assert order_line is not None
    db.add(
        Allocation(
            company_id=pkg.company_id, package_id=pkg.id, package_version=pkg.version,
            order_line_id=order_line.id, invoice_line_id=invoice_line.id,
            qty=order_line.qty + 1, unit=order_line.unit,
        )
    )  # fmt: skip
    await db.flush()
    with pytest.raises(PackageNotReady) as refused:
        await approve(
            db, actor_id=uid("u2"), package_id=pkg.id, expected_version=pkg.version,
            expected_rule_set_version=2,
        )  # fmt: skip
    codes = {v["code"] for v in refused.value.details["allocation"]}
    assert "OVER_ALLOCATION" in codes
    approvals = select(ApprovalRecord).where(ApprovalRecord.package_id == pkg.id)
    assert list(await db.scalars(approvals)) == []
