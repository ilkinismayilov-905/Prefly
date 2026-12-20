"""Inbox intake rules (B-43a): alias shape, provider signature over the raw body, replay window."""

from collections.abc import Callable

import pytest

from payproof.domain.inbox import (
    ALIAS_ALPHABET,
    ALIAS_LENGTH,
    TIMESTAMP_TOLERANCE_S,
    check_timestamp,
    generate_alias,
    is_valid_alias,
    sign,
    verify_signature,
)

SECRET = b"test-secret-not-real"
BODY = b'{"event_id":"evt_1","message_id":"<m1@example.test>"}'


def _indices(values: list[int]) -> Callable[[int], int]:
    it = iter(values)
    return lambda n: next(it)


def test_generated_alias_uses_alphabet_and_length() -> None:
    alias = generate_alias(_indices([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]))
    assert len(alias) == ALIAS_LENGTH
    assert set(alias) <= set(ALIAS_ALPHABET)
    assert alias == ALIAS_ALPHABET[:12]


def test_alias_alphabet_avoids_lookalike_characters() -> None:
    for char in "01ilo":
        assert char not in ALIAS_ALPHABET


def test_generated_alias_is_valid() -> None:
    alias = generate_alias(_indices([30] * 12))
    assert is_valid_alias(alias)


@pytest.mark.parametrize(
    "alias",
    [
        "",
        "ABCDEFGHJKMN",
        "abcdefghjk",
        "abcdefghjkmnp",
        "abcdefgh@jkm",
        "abc defghjkm",
        "abcdefghjk0n",
    ],
)
def test_invalid_alias_shapes_are_rejected(alias: str) -> None:
    assert not is_valid_alias(alias)


def test_valid_signature_verifies() -> None:
    ts = 1_800_000_000
    sig = sign(SECRET, ts, BODY)
    assert verify_signature(SECRET, ts, BODY, sig)


def test_signature_covers_raw_body_byte_for_byte() -> None:
    ts = 1_800_000_000
    sig = sign(SECRET, ts, BODY)
    assert not verify_signature(SECRET, ts, BODY + b" ", sig)
    assert not verify_signature(SECRET, ts, BODY.replace(b"evt_1", b"evt_2"), sig)


def test_signature_covers_timestamp() -> None:
    ts = 1_800_000_000
    sig = sign(SECRET, ts, BODY)
    assert not verify_signature(SECRET, ts + 1, BODY, sig)


def test_wrong_secret_is_rejected() -> None:
    ts = 1_800_000_000
    sig = sign(SECRET, ts, BODY)
    assert not verify_signature(b"another-secret", ts, BODY, sig)


def test_empty_secret_fails_closed() -> None:
    ts = 1_800_000_000
    sig = sign(b"", ts, BODY)
    assert not verify_signature(b"", ts, BODY, sig)


def test_malformed_signature_is_rejected_without_error() -> None:
    assert not verify_signature(SECRET, 1_800_000_000, BODY, "")
    assert not verify_signature(SECRET, 1_800_000_000, BODY, "zz-not-hex")


def test_timestamp_inside_tolerance_is_accepted() -> None:
    now = 1_800_000_000
    assert check_timestamp(now, now)
    assert check_timestamp(now, now - TIMESTAMP_TOLERANCE_S)
    assert check_timestamp(now, now + TIMESTAMP_TOLERANCE_S)


def test_stale_or_far_future_timestamp_is_rejected() -> None:
    now = 1_800_000_000
    assert not check_timestamp(now, now - TIMESTAMP_TOLERANCE_S - 1)
    assert not check_timestamp(now, now + TIMESTAMP_TOLERANCE_S + 1)
