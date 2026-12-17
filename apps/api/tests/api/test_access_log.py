import json
import logging

import httpx
import pytest

from payproof.core.logging import CORRELATION_HEADER, JsonFormatter, configure_logging, redact


async def test_access_log_has_path_status_and_correlation_but_no_query(
    client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="payproof.access"):
        await client.get(
            "/v1/health?q=secret-search-term&token=abc", headers={CORRELATION_HEADER: "cid-77"}
        )
    records = [r for r in caplog.records if r.name == "payproof.access"]
    assert len(records) == 1
    line = json.loads(JsonFormatter().format(records[0]))
    assert line["correlation_id"] == "cid-77"
    assert line["message"].startswith("GET /v1/health 200 ")
    assert "secret" not in json.dumps(line) and "token" not in json.dumps(line)


JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1MSJ9.c2lnbmF0dXJlLXNlY3JldA"
IDEM = "6f1c2a7e-0000-4000-8000-1dem0key0001"


@pytest.mark.parametrize(
    ("raw", "kept"),
    [
        (f"headers {{'Authorization': 'Bearer {JWT}', 'Accept': 'x'}}", "'Accept': 'x'"),
        (f"auth header: Bearer {JWT}", "auth header"),
        (f"token {JWT} rejected", "rejected"),
        (f"Idempotency-Key: {IDEM}", "Idempotency-Key"),
        (f"{{'idempotency_key': '{IDEM}'}}", "idempotency_key"),
        ("login password=hunter2&next=/", "next=/"),
        ("invite sent to aysel.m@example.az ok", "invite sent to"),
    ],
)
def test_redaction_masks_secrets_and_keeps_the_rest(raw: str, kept: str) -> None:
    out = redact(raw)
    for secret in (JWT, IDEM, "hunter2", "aysel.m@example.az", "c2lnbmF0dXJlLXNlY3JldA"):
        assert secret not in out
    assert kept in out


def test_redaction_leaves_ids_and_types_alone() -> None:
    plain = "job 0193a2b4-1111-7000-8000-000000000001 (extract_document) failed: ValueError"
    assert redact(plain) == plain


async def test_request_secrets_never_reach_the_access_log(
    client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    r = await client.post(
        "/v1/users/aysel.m@example.az/invite",  # unknown route: path is still logged
        headers={"Authorization": f"Bearer {JWT}", "Idempotency-Key": IDEM},
    )
    assert r.status_code in (401, 404, 405)
    r = await client.get("/v1/packages", headers={"Authorization": f"Bearer {JWT}"})
    assert r.status_code == 401  # a failing request: bad token
    lines = [JsonFormatter().format(rec) for rec in caplog.records]
    assert any("/v1/users/" in line for line in lines)
    text = "\n".join(lines) + caplog.text
    for secret in (JWT, IDEM, "aysel.m@example.az"):
        assert secret not in text


def test_third_party_records_are_redacted_and_payload_loggers_quiet(
    caplog: pytest.LogCaptureFixture,
) -> None:
    root = logging.getLogger().level
    configure_logging("DEBUG")
    try:
        caplog.set_level(logging.DEBUG)
        logging.getLogger("botocore.endpoint").debug("Sending body %s", "document text INV-1042")
        logging.getLogger("sqlalchemy.engine.Engine").info("[params] %s", ("document text",))
        headers = {"authorization": f"Bearer {JWT}"}
        logging.getLogger("httpx").warning("request headers %s", headers)
    finally:
        logging.getLogger().setLevel(root)
    assert "document text" not in caplog.text
    assert JWT not in caplog.text and "request headers" in caplog.text
