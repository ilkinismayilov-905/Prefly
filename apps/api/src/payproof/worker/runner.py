"""One job at a time: claim (own commit), then run in a session bound to the job's company.
A transient error → retry with backoff; a permanent one (unsupported file …) → FAILED at once;
after the final failure the handler's `failed` marks the object. Each run has a time limit, and
only the worker that still holds the claim may write its outcome."""

import asyncio
import datetime as dt
import logging
import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from payproof.core.errors import DomainError, ErrorCode
from payproof.core.logging import correlation_id
from payproof.core.settings import get_settings
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import Job
from payproof.worker.queue import JobQueue

log = logging.getLogger(__name__)
# retrying cannot change the outcome: the job fails now, with this stable code
PERMANENT = frozenset(
    {ErrorCode.UNSUPPORTED_FILE_TYPE, ErrorCode.FILE_TOO_LARGE, ErrorCode.DUPLICATE_INVOICE}
)


@dataclass(frozen=True)
class Handler:
    run: Callable[[AsyncSession, Job], Awaitable[dict[str, Any]]]  # → Job.result
    # after the last attempt; returns storage keys to delete once the failure is committed
    failed: Callable[[AsyncSession, Job], Awaitable[Sequence[str] | None]]
    purge: Callable[[Sequence[str]], Awaitable[None]] | None = None  # deletes those objects


async def run_once(
    sessions: async_sessionmaker[AsyncSession],
    queue: JobQueue,
    handlers: Mapping[str, Handler],
    limit_s: float | None = None,  # seconds per run; default JOB_TIMEOUT_S
) -> bool:
    """False when nothing was due."""
    async with sessions() as s:
        job = await queue.claim(s)
        if job is None:
            return False
        job_id, company_id, claim = job.id, job.company_id, job.locked_at
        exhausted = job.status == "FAILED"  # its worker died on the last attempt
        await s.commit()  # the claim is visible to other workers before the work starts
    token = correlation_id.set(f"job-{job_id.hex}")  # its audit rows and log lines share it
    try:
        async with sessions() as s:
            bind_tenant(s, company_id)
            if exhausted:
                handler = handlers.get((await s.get_one(Job, job_id)).kind)
                keys = await _failed(s, handler, job_id)
                await s.commit()
                await _purge(handler, keys)
            else:
                limit = get_settings().job_timeout_s if limit_s is None else limit_s
                await _run(s, queue, handlers, job_id, claim, limit)
    finally:
        correlation_id.reset(token)
    return True


async def _owned(s: AsyncSession, job_id: uuid.UUID, claim: dt.datetime | None) -> bool:
    """Fence: still RUNNING under our claim? Locked until COMMIT, so a reclaim waits for us."""
    locked_at = await s.scalar(
        select(Job.locked_at).where(Job.id == job_id, Job.status == "RUNNING").with_for_update()
    )
    return locked_at is not None and locked_at == claim


async def _run(
    s: AsyncSession,
    queue: JobQueue,
    handlers: Mapping[str, Handler],
    job_id: uuid.UUID,
    claim: dt.datetime | None,
    limit_s: float,
) -> None:
    job = await s.get_one(Job, job_id)
    kind = job.kind  # read now: after a failed flush the session cannot load attributes
    handler = handlers.get(kind)
    try:
        if handler is None:
            raise LookupError(kind)  # transient: e.g. a rolling deploy
        async with asyncio.timeout(limit_s):  # a hung handler never holds the job forever
            result = await handler.run(s, job)
        if not await _owned(s, job_id, claim):
            log.warning("job %s lost its claim; result discarded", job_id)
            await s.rollback()  # the new owner writes the outcome, never both
            return
        await queue.succeed(s, job, result)
        await s.commit()
        return
    except Exception as exc:
        # type only: messages may quote document text (security.md)
        log.warning("job %s (%s) failed: %s", job_id, kind, type(exc).__name__)
        code = exc.code if isinstance(exc, DomainError) else ErrorCode.INTERNAL_ERROR
        permanent = code in PERMANENT
        code = code if permanent else ErrorCode.INTERNAL_ERROR
        # ids and statuses only (e.g. DUPLICATE_INVOICE matches), never document text
        details = exc.details if permanent and isinstance(exc, DomainError) else None
        await s.rollback()
    if not await _owned(s, job_id, claim):
        await s.rollback()  # reclaimed meanwhile: its attempt counts, not ours
        return
    job = await s.get_one(Job, job_id)
    keys: Sequence[str] = []
    if await queue.fail(s, job, code, retry=not permanent, details=details or None):
        keys = await _failed(s, handler, job_id)
    await s.commit()  # the job ends FAILED or QUEUED either way, never stuck RUNNING
    await _purge(handler, keys)  # objects go only after the rows say the package is gone


async def _failed(s: AsyncSession, handler: Handler | None, job_id: uuid.UUID) -> Sequence[str]:
    if handler is None:
        return []
    try:
        async with s.begin_nested():  # e.g. the payload names no row of this company
            return await handler.failed(s, await s.get_one(Job, job_id)) or []
    except Exception as exc:
        log.warning("job %s failure hook failed: %s", job_id, type(exc).__name__)
        return []


async def _purge(handler: Handler | None, keys: Sequence[str]) -> None:
    if handler is None or handler.purge is None or not keys:
        return
    try:
        await handler.purge(keys)
    except Exception as exc:  # an orphan object is logged; the rows are already consistent
        log.warning("%d object(s) not deleted: %s", len(keys), type(exc).__name__)
