"""`GET /v1/events` — the company's live event stream (Server-Sent Events, ADR-0010)."""

import asyncio
import datetime as dt
import json
import logging
import time
import uuid
from collections import OrderedDict
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.api.deps import Member, Session, bearer, require
from payproof.core.auth import token_expiry
from payproof.core.logging import access, correlation_id
from payproof.domain.permissions import Permission
from payproof.realtime.hub import Hub
from payproof.services import events

log = logging.getLogger(__name__)
router = APIRouter(tags=["events"])
HEARTBEAT = 15.0  # seconds; proxies drop idle connections, clients spot dead ones
SENT_MEMORY = 1000  # event ids remembered per stream for dedupe
HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
Viewer = Annotated[Member, Depends(require(Permission.VIEW))]


def get_hub(request: Request) -> Hub:
    hub: Hub = request.app.state.hub
    return hub


def _frame(data: str) -> str:
    e = json.loads(data)
    return f"id: {e['event_id']}\nevent: {e['type']}\ndata: {data}\n\n"


class _Sent:
    """Event ids this stream already sent (bounded): a replayed event that also arrives live,
    or a repeated NOTIFY, goes out once."""

    def __init__(self, size: int = SENT_MEMORY) -> None:
        self._ids: OrderedDict[str, None] = OrderedDict()
        self._size = size

    def first_time(self, data: str) -> bool:
        event_id = str(json.loads(data).get("event_id"))
        if event_id in self._ids:
            return False
        self._ids[event_id] = None
        if len(self._ids) > self._size:
            self._ids.popitem(last=False)
        return True


async def _frames(
    hub: Hub,
    session: AsyncSession,
    company: uuid.UUID,
    last_event_id: str | None,
    expires: dt.datetime,
    cid: str | None,
) -> AsyncIterator[str]:
    sub = hub.subscribe(company)  # here, not in the route: a stream never started cannot leak it
    started = time.perf_counter()
    sent = _Sent()
    try:
        # subscribed first, then read: an event committed in between is queued, not lost
        try:
            missed = await events.replay(session, company, last_event_id)
        except SQLAlchemyError as exc:  # no replay: the client's refetch still covers the gap
            log.warning("live events: replay failed (%s)", type(exc).__name__)
            missed = []
        finally:
            await session.close()  # back to the pool: streams stay open for hours
        for old in missed:
            sent.first_time(old)
            yield _frame(old)
        while not sub.closed:
            left = (expires - dt.datetime.now(dt.UTC)).total_seconds()
            if left <= 0:
                return  # expired token: the client's next connect gets 401
            try:
                data = await asyncio.wait_for(sub.queue.get(), timeout=min(HEARTBEAT, left))
            except TimeoutError:
                yield ": ping\n\n"
                continue
            if data is None or sub.closed:
                return  # full queue or lost LISTEN: the client reconnects and refetches
            if sent.first_time(data):
                yield _frame(data)
    finally:
        hub.unsubscribe(sub)
        token = correlation_id.set(cid)
        # the stream's single access line (the middleware skips it); never the events themselves
        access.info("GET /v1/events stream %.0fms", (time.perf_counter() - started) * 1000)
        correlation_id.reset(token)


@router.get("/events")
async def stream_events(
    session: Session,
    member: Viewer,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)],
    hub: Annotated[Hub, Depends(get_hub)],
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
) -> StreamingResponse:
    expires = token_expiry(credentials.credentials)  # already verified by `member`
    await session.close()  # give the pooled connection back; the replay borrows one briefly
    return StreamingResponse(
        _frames(hub, session, member.company_id, last_event_id, expires, correlation_id.get()),
        media_type="text/event-stream",
        headers=HEADERS,
    )
