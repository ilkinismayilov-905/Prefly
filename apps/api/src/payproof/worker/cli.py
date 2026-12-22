"""`uv run payproof-worker` — process jobs until SIGINT/SIGTERM; the current job finishes first."""

import asyncio
import contextlib
import logging
import signal

from payproof.core.db import get_sessionmaker
from payproof.core.logging import configure_logging
from payproof.core.settings import get_settings
from payproof.extraction.pipeline import adapter_extractor, get_adapter
from payproof.repositories import models  # noqa: F401 — registers every table and the guard
from payproof.services.import_create import JOB as IMPORT_JOB
from payproof.services.import_create import PURGE_JOB as IMPORT_PURGE_JOB
from payproof.services.intake import PURGE_JOB
from payproof.storage.s3 import get_storage
from payproof.worker.create import create_handler
from payproof.worker.extract import extract_handler
from payproof.worker.import_purge import import_purge_handler
from payproof.worker.imports import import_handler
from payproof.worker.inbound import INBOUND_PROCESS_JOB, inbound_process_handler
from payproof.worker.inbound_purge import INBOUND_RAW_PURGE_JOB, inbound_raw_purge_handler
from payproof.worker.intake import purge_handler
from payproof.worker.queue import PostgresQueue
from payproof.worker.receivable_reminders import (
    RECEIVABLE_REMINDERS_JOB,
    receivable_reminders_handler,
)
from payproof.worker.runner import Handler, run_once

log = logging.getLogger(__name__)
IDLE_POLL = 1.0  # seconds between checks when the queue is empty


def handlers() -> dict[str, Handler]:
    storage = get_storage()
    extract = adapter_extractor(get_adapter(), storage)
    return {
        "extract_document": extract_handler(extract),
        "create_package": create_handler(extract, storage),  # storage: duplicate cleanup
        PURGE_JOB: purge_handler(storage),  # expired upload sessions (B-39a)
        IMPORT_JOB: import_handler(  # bulk import (B-40a)
            get_sessionmaker(), storage, get_settings().import_parallelism
        ),
        IMPORT_PURGE_JOB: import_purge_handler(storage),  # expired import batches (B-40b)
        INBOUND_PROCESS_JOB: inbound_process_handler(storage),
        INBOUND_RAW_PURGE_JOB: inbound_raw_purge_handler(storage),  # raw .eml retention (B-43b)
        RECEIVABLE_REMINDERS_JOB: receivable_reminders_handler(),  # B-45b reminder job
    }


async def _main() -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    sessions, queue, known = get_sessionmaker(), PostgresQueue(), handlers()
    log.info("worker started")
    while not stop.is_set():
        if not await run_once(sessions, queue, known):
            with contextlib.suppress(TimeoutError):  # idle: wait, but wake up on stop
                await asyncio.wait_for(stop.wait(), timeout=IDLE_POLL)
    log.info("worker stopped")


def run() -> None:
    configure_logging(get_settings().log_level)
    asyncio.run(_main())
