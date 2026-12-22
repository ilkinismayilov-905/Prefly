"""Exporting a package opens its receivable once, with the invoice total (B-45a)."""

import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import RequirementSet
from payproof.repositories.models.receivables import Receivable
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.seed.packages import version_id
from payproof.services.export import export
from payproof.services.package_query import load_states
from payproof.storage.s3 import get_storage

pytestmark = pytest.mark.asyncio


async def _export_pkg_1035(db: AsyncSession) -> uuid.UUID:
    [state] = await load_states(db, [uid("pkg_1035")])
    assert state.rule_set_id is not None
    rs = await db.get_one(RequirementSet, state.rule_set_id)
    invoice = version_id("pkg_1035", "invoice", 1)
    done = await export(
        db, get_storage(), actor_id=uid("u1"), package_id=uid("pkg_1035"), expected_version=1,
        expected_rule_set_version=rs.version, version_ids=[invoice],
    )  # fmt: skip
    return done.export.id


async def test_export_opens_one_receivable_with_the_invoice_total(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    [state] = await load_states(db, [uid("pkg_1035")])
    await _export_pkg_1035(db)
    rec = await db.scalar(select(Receivable).where(Receivable.package_id == uid("pkg_1035")))
    assert rec is not None
    assert state.total is not None and rec.amount == state.total.amount
    assert rec.currency == state.total.currency


async def test_second_export_opens_no_second_receivable(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, COMPANY_ID)
    await _export_pkg_1035(db)
    await _export_pkg_1035(db)  # idempotent export: same record, no new receivable
    count = await db.scalar(
        select(func.count()).select_from(Receivable).where(Receivable.package_id == uid("pkg_1035"))
    )
    assert count == 1
