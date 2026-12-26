"""Receivable HTTP routes: 404 on unknown package and 403 for operator POSTs."""

import uuid

import httpx
import pytest

from payproof.core.auth import issue_dev_token
from payproof.core.settings import get_settings
from payproof.seed.fixtures import uid

_PAYMENT = {"amount": "10.00", "currency": "AZN", "entry_date": "2026-01-15", "reference": "PAY-1"}
_REVERSE = {"reference": "REV-1"}


def _headers(user: str) -> dict[str, str]:
    token, _ = issue_dev_token(uid(user), get_settings().jwt_secret.get_secret_value())
    return {"Authorization": f"Bearer {token}", "Idempotency-Key": str(uuid.uuid4())}


@pytest.mark.usefixtures("seeded")
async def test_unknown_package_returns_404(client: httpx.AsyncClient) -> None:
    pkg_id = uuid.uuid4()
    r = await client.get(f"/v1/packages/{pkg_id}/receivable", headers=_headers("u2"))
    assert r.status_code == 404
    r = await client.post(
        f"/v1/packages/{pkg_id}/receivable/payments", json=_PAYMENT, headers=_headers("u2")
    )
    assert r.status_code == 404


@pytest.mark.usefixtures("seeded")
async def test_operator_post_returns_403(client: httpx.AsyncClient) -> None:
    r = await client.post(
        f"/v1/packages/{uuid.uuid4()}/receivable/payments", json=_PAYMENT, headers=_headers("u1")
    )
    assert r.status_code == 403
    r = await client.post(
        f"/v1/receivable-entries/{uuid.uuid4()}/reverse", json=_REVERSE, headers=_headers("u1")
    )
    assert r.status_code == 403


@pytest.mark.usefixtures("seeded")
async def test_report_is_readable_by_every_member_and_csv_is_safe(
    client: httpx.AsyncClient,
) -> None:
    for user in ("u1", "u2"):
        r = await client.get("/v1/receivables", headers=_headers(user))
        assert r.status_code == 200, r.text
        body = r.json()
        assert set(body) >= {"items", "totals", "total_count", "excluded_unknown_due"}
    csv = await client.get("/v1/receivables?format=csv", headers=_headers("u1"))
    assert csv.status_code == 200
    assert csv.headers["content-type"].startswith("text/csv")
    assert csv.text.startswith("\ufeffinvoice_number,customer,currency")


@pytest.mark.usefixtures("seeded")
async def test_report_rejects_bad_filters(client: httpx.AsyncClient) -> None:
    h = _headers("u1")
    assert (
        await client.get("/v1/receivables?from=2026-07-02&to=2026-07-01", headers=h)
    ).status_code == 422
    assert (await client.get("/v1/receivables?currency=EUR", headers=h)).status_code in (400, 422)
    assert (await client.get("/v1/receivables?cursor=%21%21", headers=h)).status_code in (400, 422)
    assert (await client.get("/v1/receivables?limit=0", headers=h)).status_code in (400, 422)
    assert (await client.get("/v1/receivables")).status_code == 401


@pytest.mark.usefixtures("seeded")
async def test_reminder_preview_needs_the_manage_permission(client: httpx.AsyncClient) -> None:
    url = f"/v1/packages/{uuid.uuid4()}/receivable/reminder-preview"
    assert (await client.get(url, headers=_headers("u1"))).status_code == 403  # operator
    assert (await client.get(url, headers=_headers("u2"))).status_code in (403, 404)
