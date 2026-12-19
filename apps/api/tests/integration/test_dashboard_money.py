"""B-41 money: blocked value vs measurable mismatch, per currency, each package counted once."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import CheckResult
from payproof.schemas.packages import CurrencyTotal
from payproof.seed.cli import seed
from payproof.seed.fixtures import uid
from payproof.services.dashboard_money import blocked_value, per_currency
from payproof.services.package_query import load_states


def totals(items: list[CurrencyTotal]) -> list[tuple[str, str, int]]:
    return [(t.total.amount, t.total.currency, t.package_count) for t in items]


async def test_blocked_value_is_separate_from_measurable_mismatch(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, uid("company_a"))
    b = blocked_value(await load_states(db))
    assert b.package_count == 8
    # AZN and USD never summed together
    assert totals(b.invoice_value) == [("29706.00", "AZN", 7), ("1800.00", "USD", 1)]
    # only INV-1044's R-005 difference has evidence; the other 7 are a data gap, not "savings"
    assert [
        (x.amount.amount, x.amount.currency, x.package_count) for x in b.measurable_mismatch
    ] == [("500.00", "AZN", 1)]
    assert (b.unmeasured_package_count, b.data_gap) == (7, True)
    assert "saving" not in b.model_dump_json().lower()


async def test_package_with_two_failing_rules_counts_once(db: AsyncSession) -> None:
    await seed(db)
    bind_tenant(db, uid("company_a"))
    before = blocked_value(await load_states(db))
    inv_1044 = next(s for s in await load_states(db) if s.package.invoice_number == "INV-1044")
    assert inv_1044.run is not None
    r007 = await db.scalar(
        select(CheckResult).where(
            CheckResult.validation_run_id == inv_1044.run.id, CheckResult.rule_id == "R-007"
        )
    )
    assert r007 is not None
    r007.outcome, r007.cascade = "FAIL", False  # a second primary problem, same package
    await db.flush()
    states = await load_states(db)
    assert len(next(s for s in states if s.package.id == inv_1044.package.id).blockers) == 2
    after = blocked_value(states)
    assert after.package_count == before.package_count == 8
    assert totals(after.invoice_value) == totals(before.invoice_value)
    assert after.measurable_mismatch[0].package_count == 1


def test_empty_period_has_no_money_and_no_gap() -> None:
    b = blocked_value([])
    assert (b.package_count, b.unmeasured_package_count, b.data_gap) == (0, 0, False)
    assert b.invoice_value == per_currency([]) == []
    assert b.measurable_mismatch == []
