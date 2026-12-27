"""I-46b ③: synthetic volume baseline. Runs only with PAYPROOF_VOLUME=1 (`make volume`-style,
not in CI): clones the demo packages to N rows, then times the package list and prints the
numbers to compare against the baseline in docs/progress/prefly.md."""

import os
import statistics
import time
import tracemalloc
import uuid
from collections.abc import Callable

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.seed.identity import COMPANY_ID

Auth = Callable[[str], dict[str, str]]
N = int(os.environ.get("PAYPROOF_VOLUME_N", "2000"))
P95_LIMIT_S = 2.0

pytestmark = pytest.mark.skipif(
    os.environ.get("PAYPROOF_VOLUME") != "1", reason="volume baseline: set PAYPROOF_VOLUME=1"
)


async def _clone(db: AsyncSession, n: int) -> None:
    bind_tenant(db, COMPANY_ID)
    await db.execute(
        text(
            """
            INSERT INTO invoice_packages (id, company_id, customer_id, owner_id, invoice_number,
                invoice_number_norm, currency, invoice_date, version, processing)
            SELECT gen_random_uuid(), p.company_id, p.customer_id, p.owner_id,
                   'VOL-' || g, 'vol' || g, p.currency, p.invoice_date, 1, false
            FROM generate_series(1, :n) AS g
            CROSS JOIN (SELECT * FROM invoice_packages WHERE deleted_at IS NULL LIMIT 1) AS p
            """
        ),
        {"n": n},
    )


async def test_package_list_p95_at_volume(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    await _clone(seeded, N)
    headers = auth("u2")
    tracemalloc.start()
    times: list[float] = []
    body: dict[str, object] = {}
    for _ in range(20):
        t0 = time.perf_counter()
        r = await client.get("/v1/packages?limit=50", headers=headers)
        times.append(time.perf_counter() - t0)
        assert r.status_code == 200, r.text
        body = r.json()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    p95 = sorted(times)[int(len(times) * 0.95) - 1]
    print(  # noqa: T201 — the point of this test is the printed measurement
        f"VOLUME rows={N + 14} list_p95={p95 * 1000:.0f}ms "
        f"median={statistics.median(times) * 1000:.0f}ms peak_py_mem={peak / 1e6:.1f}MB "
        f"page={len(body.get('items', []))}"  # type: ignore[arg-type]
    )
    assert p95 < P95_LIMIT_S
    assert uuid.UUID(str(body["items"][0]["id"]))  # type: ignore[index]
