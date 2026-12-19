"""Smart Upload grouping (B-39b): one proposal per invoice with evidence and what is missing;
a confirmed group goes through the existing package pipeline exactly once."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput
from payproof.domain.classification import DocKind
from payproof.domain.grouping import LinkReason, Unassigned
from payproof.domain.requirements import Needed, Stage
from payproof.repositories.models import Document, InvoicePackage, Membership, User
from payproof.services import intake_classify, intake_groups
from payproof.services.intake_groups import Confirmation
from tests.integration.factories import Tenant, add, make_rules
from tests.integration.test_intake_classify import text_pdf, upload_files
from tests.integration.test_upload_service import FakeStorage


async def test_each_invoice_is_its_own_proposal_with_what_it_lacks(
    db: AsyncSession, a: Tenant
) -> None:
    rules = await make_rules(db, a)  # requires order and delivery note for approval
    storage = FakeStorage()
    s, (inv1, inv2, order) = await upload_files(
        db, storage, a,
        ("INV-1.pdf", text_pdf("FAKTURA", "VOEN 1402375611", "PO-111")),
        ("INV-2.pdf", text_pdf("FAKTURA", "PO-222")),
        ("PO-111.pdf", text_pdf("SIFARIS")),
    )  # fmt: skip
    await intake_classify.classify_session(db, storage, s)
    p = await intake_groups.proposal(db, s)
    assert p.unassigned == []
    one, two = p.groups
    assert one.invoice_file_id == inv1.id and two.invoice_file_id == inv2.id
    assert [(li.file_id, li.reason) for li in one.links] == [(order.id, LinkReason.PO_NUMBER)]
    assert (one.customer_id, one.rule_set_version) == (a.customer.id, rules.version)
    assert one.missing == [
        (Needed.RESPONSIBLE, Stage.CREATE),
        (Needed.DELIVERY_NOTE, Stage.APPROVAL),
    ]
    assert (two.customer_id, two.links, two.rule_set_version) == (None, (), None)
    assert two.missing == [(Needed.CUSTOMER, Stage.CREATE), (Needed.RESPONSIBLE, Stage.CREATE)]


async def _packages(db: AsyncSession) -> int:
    return await db.scalar(select(func.count()).select_from(InvoicePackage)) or 0


async def test_a_confirmed_group_creates_one_package_however_often_it_is_sent(
    db: AsyncSession, a: Tenant
) -> None:
    storage = FakeStorage()
    s, (inv, order) = await upload_files(
        db, storage, a, ("INV-3.pdf", text_pdf("FAKTURA")), ("PO-333.pdf", text_pdf("x"))
    )
    await intake_classify.classify_session(db, storage, s)
    c = Confirmation(inv.id, a.customer.id, a.user.id, order_file_id=order.id)
    before = await _packages(db)
    first = await intake_groups.confirm(db, storage, actor_id=a.user.id, upload=s, c=c)
    again = await intake_groups.confirm(db, storage, actor_id=a.user.id, upload=s, c=c)
    assert first == again and first[0] == 202
    assert await _packages(db) == before + 1
    pkg_id = first[1]["package_id"]
    docs = await db.scalars(select(Document.type).where(Document.package_id == pkg_id))
    assert sorted(docs) == ["invoice", "order"]
    for row in (inv, order):
        await db.refresh(row)
        assert str(row.package_id) == pkg_id
    p = await intake_groups.proposal(db, s)
    assert str(p.groups[0].package_id) == pkg_id and p.groups[0].missing == []
    colleague = User(email="colleague-39b@tenant.test", full_name="Həmkar", title="Operator")
    await add(db, colleague)
    await add(db, Membership(user_id=colleague.id, company_id=a.company.id, role="operator"))
    with pytest.raises(Conflict):  # other choices for a confirmed invoice: no second package
        other = Confirmation(inv.id, a.customer.id, colleague.id)
        await intake_groups.confirm(db, storage, actor_id=a.user.id, upload=s, c=other)
    assert await _packages(db) == before + 1


async def test_unknown_files_never_make_a_package(db: AsyncSession, a: Tenant) -> None:
    """(Another tenant's customer: tests/api — each request rolls back its own claim.)"""
    storage = FakeStorage()
    s, (scan, inv, note) = await upload_files(
        db, storage, a,
        ("scan.pdf", text_pdf("x")), ("INV-4.pdf", text_pdf("x")), ("TS-4.pdf", text_pdf("x")),
    )  # fmt: skip
    await intake_classify.classify_session(db, storage, s)
    p = await intake_groups.proposal(db, s)
    assert dict(p.unassigned) == {scan.id: Unassigned.UNKNOWN_KIND, note.id: Unassigned.NO_MATCH}
    before = await _packages(db)
    bad = [
        (Confirmation(scan.id, a.customer.id, a.user.id), InvalidInput),  # UNKNOWN invoice
        (Confirmation(inv.id, a.customer.id, a.user.id, order_file_id=note.id), InvalidInput),
        (Confirmation(note.id, a.customer.id, a.user.id, order_file_id=inv.id), InvalidInput),
    ]
    for c, error in bad:
        with pytest.raises(error):
            await intake_groups.confirm(db, storage, actor_id=a.user.id, upload=s, c=c)
    assert await _packages(db) == before
    await intake_classify.set_kind(
        db, actor_id=a.user.id, upload=s, file_id=scan.id, kind=DocKind.ORDER
    )  # a person decides; then the file may join
    c = Confirmation(inv.id, a.customer.id, a.user.id, order_file_id=scan.id)
    status, _ = await intake_groups.confirm(db, storage, actor_id=a.user.id, upload=s, c=c)
    assert status == 202 and await _packages(db) == before + 1
