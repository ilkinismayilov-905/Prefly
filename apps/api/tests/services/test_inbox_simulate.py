"""Inbound mail simulator (W-43 ③): the request it builds is accepted by the real verifier and
adapter, and it refuses to run outside dev/test or without the secret in the environment."""

import pytest

from payproof.domain.inbox import verify_signature
from payproof.seed import inbox_simulate as sim
from payproof.services.inbox_adapters import WebhookJsonAdapter

SECRET = b"local-simulator-secret-for-tests-only"
NOW = 1_800_000_000


def test_built_request_passes_the_real_verifier_and_adapter() -> None:
    body, signature = sim.build_request(
        alias="abcdefghjkmn", event_id="e-1", message_id="<m-1@x>", secret=SECRET, now=NOW
    )

    assert verify_signature(SECRET, NOW, body, signature)
    parsed = WebhookJsonAdapter().parse(body)
    assert parsed.alias == "abcdefghjkmn"
    assert parsed.event.provider_event_id == "e-1"
    assert parsed.event.message_id == "<m-1@x>"


def test_a_tampered_body_fails_verification() -> None:
    body, signature = sim.build_request(
        alias="abcdefghjkmn", event_id="e-1", message_id="<m-1@x>", secret=SECRET, now=NOW
    )

    assert not verify_signature(SECRET, NOW, body + b" ", signature)


def test_refuses_outside_local_environments(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sim, "get_settings", lambda: _Settings(env="prod"))
    monkeypatch.setenv(sim.SECRET_ENV, "x")

    assert sim.main(["--alias", "abcdefghjkmn"]) == 2


def test_refuses_without_the_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sim, "get_settings", lambda: _Settings(env="dev"))
    monkeypatch.delenv(sim.SECRET_ENV, raising=False)

    assert sim.main(["--alias", "abcdefghjkmn"]) == 2


class _Settings:
    def __init__(self, env: str) -> None:
        self.env = env
