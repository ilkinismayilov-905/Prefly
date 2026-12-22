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
