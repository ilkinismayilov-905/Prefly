"""Integration tests for receivable reminder job wiring in receivables service."""

import datetime as dt
import json
import uuid
from collections.abc import Mapping
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models.receivables import Receivable
from payproof.services import receivables as svc
from tests.integration.factories import Tenant, add, make_tenant, package

pytestmark = pytest.mark.asyncio

BASIS = dt.date(2026, 6, 1)
REMINDER_KIND = "receivable_reminder"


async def _open(
    db: AsyncSession, *, amount: str = "6000.00", term: int | None = 30
) -> tuple[Tenant, Receivable, uuid.UUID]:
    t = await make_tenant(db)
    bind_tenant(db, t.company.id)
    pkg = package(t, "INV-7001")
    await add(db, pkg)
    rec = await svc.open_for_export(
        db,
        company_id=t.company.id,
        package_id=pkg.id,
        customer_id=t.customer.id,
        currency="AZN",
        amount=Decimal(amount),
        basis_date=BASIS,
        payment_term_days=term,
    )
    return t, rec, pkg.id


async def _pay(
    db: AsyncSession, t: Tenant, rec: Receivable, amount: str, reference: str
) -> uuid.UUID:
    entry = await svc.record_payment(
        db,
        actor_id=t.user.id,
        company_id=t.company.id,
        receivable_id=rec.id,
        amount=Decimal(amount),
        currency="AZN",
        entry_date=dt.date(2026, 6, 10),
        reference=reference,
    )
    return entry.id


async def _reminder_jobs(db: AsyncSession, company_id: uuid.UUID) -> list[RowMapping]:
    result = await db.execute(
        text("SELECT * FROM jobs WHERE company_id = :company_id AND kind = :kind"),
        {"company_id": company_id, "kind": REMINDER_KIND},
    )
    return list(result.mappings().all())


def _payload(row: RowMapping) -> dict[str, Any]:
    raw = row["payload"]
    parsed = json.loads(raw) if isinstance(raw, str) else raw
    assert isinstance(parsed, Mapping)
    return {str(k): v for k, v in parsed.items()}


def _receivable_id(row: RowMapping) -> str | None:
    value = _payload(row).get("receivable_id")
    if value is None:
        value = row.get("receivable_id")
    return str(value) if value is not None else None


async def test_open_for_export_enqueues_receivable_reminder(db: AsyncSession) -> None:
    t, rec, _ = await _open(db, amount="6000.00")
    await db.flush()
    rows = await _reminder_jobs(db, t.company.id)
    assert len(rows) == 1
    assert _receivable_id(rows[0]) == str(rec.id)


async def test_record_payment_enqueues_second_reminder_with_updated_balance(
    db: AsyncSession,
) -> None:
    t, rec, _ = await _open(db, amount="6000.00")
    company_id, receivable_id = t.company.id, rec.id
    await db.flush()
    before = await _reminder_jobs(db, company_id)
    assert len(before) == 1

    await _pay(db, t, rec, "2000.00", "P-1")
    after = await _reminder_jobs(db, company_id)
    assert len(after) == 2
    assert all(_receivable_id(row) == str(receivable_id) for row in after)

    before_ids = {row.get("id") for row in before if row.get("id") is not None}
    new_rows = [row for row in after if row.get("id") not in before_ids]
    if len(new_rows) == 1:
        assert Decimal(str(_payload(new_rows[0])["balance"])) == Decimal("4000.00")
    else:
        balances = [Decimal(str(_payload(row)["balance"])) for row in after]
        assert Decimal("4000.00") in balances
