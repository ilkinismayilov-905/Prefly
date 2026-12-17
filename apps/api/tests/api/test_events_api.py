import asyncio
import datetime as dt
import json
import uuid

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.api import events as api
from payproof.core.auth import TOKEN_TTL, issue_dev_token
from payproof.core.settings import get_settings
from payproof.realtime.hub import Hub
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.services import events as events_service
from payproof.services.audit import record
from tests.integration.factories import make_tenant


def _token(lives: float) -> dict[str, str]:
    """u1's token that expires `lives` seconds from now (ASGITransport returns the body only
    once the stream ends — the expiry ends it)."""
    issued = dt.datetime.now(dt.UTC) - TOKEN_TTL + dt.timedelta(seconds=lives)
    token, _ = issue_dev_token(uid("u1"), get_settings().jwt_secret.get_secret_value(), issued)
    return {"Authorization": f"Bearer {token}"}


def _event(company: uuid.UUID) -> str:
    return json.dumps(
        {"event_id": str(uuid.uuid4()), "company_id": str(company), "type": "package.updated"}
    )


async def _subscribed(hub: Hub, n: int = 1) -> None:
    for _ in range(200):
        if hub.count() == n:
            return
        await asyncio.sleep(0.01)
    pytest.fail(f"{hub.count()} subscribers, expected {n}")


async def test_needs_a_token(client: httpx.AsyncClient) -> None:
    r = await client.get("/v1/events")
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_streams_own_company_events_pings_and_closes_at_token_expiry(
    client: httpx.AsyncClient, app: FastAPI, seeded: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(api, "HEARTBEAT", 0.1)
    hub: Hub = app.state.hub
    request = asyncio.create_task(
        client.get("/v1/events", headers={**_token(2.0), "Last-Event-ID": "x"})
    )
    await _subscribed(hub)
    own, foreign = _event(COMPANY_ID), _event(uuid.uuid4())
    hub.dispatch(foreign)
    hub.dispatch(own)
    r = await asyncio.wait_for(request, timeout=5)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert (r.headers["cache-control"], r.headers["x-accel-buffering"]) == ("no-cache", "no")
    body = r.text
    sent = json.loads(own)
    assert f"id: {sent['event_id']}\nevent: package.updated\ndata: {own}\n\n" in body
    assert json.loads(foreign)["event_id"] not in body  # another tenant's event never arrives
    assert ": ping\n\n" in body
    assert hub.count() == 0  # stream closed by the expiry, subscriber removed


async def test_client_leaving_removes_the_subscriber(
    client: httpx.AsyncClient, app: FastAPI, seeded: AsyncSession
) -> None:
    hub: Hub = app.state.hub
    request = asyncio.create_task(client.get("/v1/events", headers=_token(60)))
    await _subscribed(hub)
    request.cancel()
    await asyncio.gather(request, return_exceptions=True)
    await _subscribed(hub, 0)


async def test_full_queue_ends_the_stream(
    client: httpx.AsyncClient, app: FastAPI, seeded: AsyncSession
) -> None:
    hub: Hub = app.state.hub
    request = asyncio.create_task(client.get("/v1/events", headers=_token(60)))
    await _subscribed(hub)
    [sub] = [s for subs in hub._subs.values() for s in subs]
    sub.close()  # what an overflow or a lost LISTEN connection does
    r = await asyncio.wait_for(request, timeout=5)
    assert r.status_code == 200 and hub.count() == 0


T0 = dt.datetime(2030, 1, 1, 9, 0, tzinfo=dt.UTC)  # after the whole seeded history


async def _audit(db: AsyncSession, company: uuid.UUID, minute: int) -> str:
    """A committed-looking audit row (the stream's session shares the test transaction)."""
    e = await record(
        db,
        actor_id=None,
        action="rules.changed",
        message="x",
        company_id=company,
        at=T0 + dt.timedelta(minutes=minute),
    )
    return str(e.id)


async def _reconnect(
    client: httpx.AsyncClient, app: FastAPI, last: str, live: list[str] | None = None
) -> list[str]:
    """Event ids of a stream opened with `Last-Event-ID: last`, in the order they arrived."""
    hub: Hub = app.state.hub
    request = asyncio.create_task(
        client.get("/v1/events", headers={**_token(1.0), "Last-Event-ID": last})
    )
    await _subscribed(hub)
    for data in live or []:
        hub.dispatch(data)
    r = await asyncio.wait_for(request, timeout=5)
    assert r.status_code == 200
    return [line[4:] for line in r.text.splitlines() if line.startswith("id: ")]


async def test_reconnect_replays_missed_events_in_order(
    client: httpx.AsyncClient, app: FastAPI, seeded: AsyncSession
) -> None:
    seen = await _audit(seeded, COMPANY_ID, 0)
    later = await _audit(seeded, COMPANY_ID, 2)  # written first, happened later
    missed = await _audit(seeded, COMPANY_ID, 1)
    assert await _reconnect(client, app, seen) == [missed, later]


async def test_same_transaction_siblings_are_never_skipped(
    client: httpx.AsyncClient, app: FastAPI, seeded: AsyncSession
) -> None:
    # one transaction = one created_at; uuid7 order inside a millisecond is random
    batch = {await _audit(seeded, COMPANY_ID, 0) for _ in range(3)}
    anchor = sorted(batch)[1]
    assert set(await _reconnect(client, app, anchor)) == batch - {anchor}


async def test_replayed_event_arriving_live_is_sent_once(
    client: httpx.AsyncClient, app: FastAPI, seeded: AsyncSession
) -> None:
    seen = await _audit(seeded, COMPANY_ID, 0)
    missed = await _audit(seeded, COMPANY_ID, 1)
    again = json.dumps({"event_id": missed, "company_id": str(COMPANY_ID), "type": "x.y"})
    fresh = _event(COMPANY_ID)
    ids = await _reconnect(client, app, seen, live=[again, fresh, fresh])
    assert ids == [missed, json.loads(fresh)["event_id"]]


async def test_replay_never_crosses_tenants(
    client: httpx.AsyncClient, app: FastAPI, seeded: AsyncSession
) -> None:
    other = await make_tenant(seeded)
    seen = await _audit(seeded, COMPANY_ID, 0)
    await _audit(seeded, other.company.id, 1)  # after the anchor, but another company's
    missed = await _audit(seeded, COMPANY_ID, 2)
    assert await _reconnect(client, app, seen) == [missed]
    # another company's event id as the anchor: unknown here, nothing is replayed
    foreign = await _audit(seeded, other.company.id, 0)
    assert await _reconnect(client, app, foreign) == []


@pytest.mark.parametrize("last", ["x", "", str(uuid.uuid4()), "0" * 500])
async def test_unknown_last_event_id_replays_nothing(
    client: httpx.AsyncClient, app: FastAPI, seeded: AsyncSession, last: str
) -> None:
    await _audit(seeded, COMPANY_ID, 1)
    assert await _reconnect(client, app, last) == []  # the client's refetch covers the gap


async def test_too_long_a_gap_is_not_replayed(
    client: httpx.AsyncClient, app: FastAPI, seeded: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(events_service, "REPLAY_LIMIT", 2)
    seen = await _audit(seeded, COMPANY_ID, 0)
    for minute in (1, 2, 3):
        await _audit(seeded, COMPANY_ID, minute)
    assert await _reconnect(client, app, seen) == []  # bounded: refetch instead of a flood


async def test_stream_is_one_access_line_without_events(
    client: httpx.AsyncClient,
    app: FastAPI,
    seeded: AsyncSession,
    caplog: pytest.LogCaptureFixture,
) -> None:
    hub: Hub = app.state.hub
    caplog.set_level("INFO", logger="payproof.access")
    request = asyncio.create_task(client.get("/v1/events", headers=_token(1.5)))
    await _subscribed(hub)
    secret = _event(COMPANY_ID)
    hub.dispatch(secret)
    await asyncio.wait_for(request, timeout=5)
    lines = [r for r in caplog.records if r.name == "payproof.access" and "/v1/events" in r.message]
    assert len(lines) == 1 and "stream" in lines[0].message and "ms" in lines[0].message
    assert json.loads(secret)["event_id"] not in caplog.text
