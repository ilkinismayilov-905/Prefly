"""Local inbound mail simulator (W-43 ③): one signed webhook-json event through the real receive
path. Dev and test only; the secret is read from an env var, never stored in the repo."""

import argparse
import asyncio
import datetime as dt
import json
import os
import sys
import time
import uuid
from typing import Any

from payproof.core.db import get_sessionmaker
from payproof.core.settings import get_settings
from payproof.domain.inbox import sign
from payproof.services.inbox import receive_event
from payproof.services.inbox_adapters import WebhookJsonAdapter

PROVIDER = "webhook-json"
SECRET_ENV = "PAYPROOF_INBOX_SECRET"  # noqa: S105 - name of the env var, not a secret value
LOCAL_ENVS = frozenset({"dev", "test"})


def build_request(
    *, alias: str, event_id: str, message_id: str, secret: bytes, now: int
) -> tuple[bytes, str]:
    """The exact body and signature the receive path verifies; pure, so tests need no database."""
    payload: dict[str, Any] = {
        "to": f"{alias}@inbox.local",
        "event_id": event_id,
        "message_id": message_id,
        "from": "simulator@inbox.local",
        "received_at": dt.datetime.fromtimestamp(now, dt.UTC).isoformat(),
        "attachments": [],
    }
    body = json.dumps(payload, sort_keys=True).encode()
    return body, sign(secret, now, body)


async def simulate(*, alias: str, event_id: str, message_id: str, secret: bytes) -> str:
    now = int(time.time())
    body, signature = build_request(
        alias=alias, event_id=event_id, message_id=message_id, secret=secret, now=now
    )
    parsed = WebhookJsonAdapter().parse(body)
    async with get_sessionmaker()() as session:
        result = await receive_event(
            session,
            provider=PROVIDER,
            secret=secret,
            signature_hex=signature,
            timestamp=now,
            raw_body=body,
            alias=parsed.alias,
            event=parsed.event,
        )
        await session.commit()
    return result.status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Simulate one inbound mail event (local only).")
    parser.add_argument("--alias", required=True)
    parser.add_argument("--event-id", default=f"sim-{uuid.uuid4().hex[:12]}")
    parser.add_argument("--message-id", default=None)
    args = parser.parse_args(argv)

    env = get_settings().env
    if env not in LOCAL_ENVS:
        sys.stderr.write(f"refused: simulator runs only in {sorted(LOCAL_ENVS)}, got {env!r}\n")
        return 2
    secret_text = os.environ.get(SECRET_ENV, "")
    if not secret_text:
        sys.stderr.write(f"refused: set {SECRET_ENV} to the local inbox secret\n")
        return 2

    message_id = args.message_id or f"<{args.event_id}@simulator.local>"
    status = asyncio.run(
        simulate(
            alias=args.alias,
            event_id=args.event_id,
            message_id=message_id,
            secret=secret_text.encode(),
        )
    )
    sys.stdout.write(json.dumps({"event_id": args.event_id, "status": status}) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
