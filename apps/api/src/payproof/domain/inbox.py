"""Pure domain helpers for inbox aliases, HMAC-SHA256 signatures, and timestamps."""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Callable
from typing import Final

ALIAS_ALPHABET: Final[str] = "abcdefghjkmnpqrstuvwxyz23456789"
ALIAS_LENGTH: Final[int] = 12
TIMESTAMP_TOLERANCE_S: Final[int] = 300

_ALIAS_ALPHABET_SET: Final[frozenset[str]] = frozenset(ALIAS_ALPHABET)

__all__ = [
    "ALIAS_ALPHABET",
    "ALIAS_LENGTH",
    "TIMESTAMP_TOLERANCE_S",
    "attachments_fingerprint",
    "check_timestamp",
    "generate_alias",
    "is_valid_alias",
    "sign",
    "verify_signature",
]


def generate_alias(randbelow: Callable[[int], int]) -> str:
    """Generate an inbox alias of ALIAS_LENGTH characters using randbelow."""
    alphabet_size = len(ALIAS_ALPHABET)
    return "".join(ALIAS_ALPHABET[randbelow(alphabet_size)] for _ in range(ALIAS_LENGTH))


def is_valid_alias(s: str) -> bool:
    """Return True only when s has ALIAS_LENGTH chars all in ALIAS_ALPHABET."""
    return (
        isinstance(s, str) and len(s) == ALIAS_LENGTH and all(ch in _ALIAS_ALPHABET_SET for ch in s)
    )


def sign(secret: bytes, timestamp: int, body: bytes) -> str:
    """Return the hex HMAC-SHA256 digest over f'{timestamp}.' + body."""
    prefix = f"{timestamp}.".encode("ascii")
    mac = hmac.new(secret, prefix, hashlib.sha256)
    mac.update(body)
    return mac.hexdigest()


def verify_signature(
    secret: bytes,
    timestamp: int,
    body: bytes,
    signature_hex: str,
) -> bool:
    """Verify a hex HMAC-SHA256 signature safely without raising."""
    if not isinstance(secret, bytes) or not secret:
        return False
    if isinstance(timestamp, bool) or not isinstance(timestamp, int):
        return False
    if not isinstance(body, bytes):
        return False
    if not isinstance(signature_hex, str) or not signature_hex.isascii():
        return False
    try:
        expected = sign(secret, timestamp, body)
        return hmac.compare_digest(expected, signature_hex)
    except (TypeError, ValueError):
        return False


def check_timestamp(
    now: int,
    timestamp: int,
    tolerance_s: int = TIMESTAMP_TOLERANCE_S,
) -> bool:
    """Return True when abs(now - timestamp) <= tolerance_s."""
    return abs(now - timestamp) <= tolerance_s


_LOWER_HEX_SET: Final[frozenset[str]] = frozenset("0123456789abcdef")


def attachments_fingerprint(sha256s: list[str]) -> str | None:
    """Return a deterministic SHA-256 hex fingerprint over sorted unique attachment hashes."""
    if not sha256s:
        return None
    for digest in sha256s:
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or not all(ch in _LOWER_HEX_SET for ch in digest)
        ):
            raise ValueError("each sha256 must be 64 lowercase hex characters")
    payload = "\n".join(sorted(set(sha256s))).encode("ascii")
    return hashlib.sha256(payload).hexdigest()
