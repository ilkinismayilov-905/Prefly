"""Attachment fingerprint for inbox dedupe (B-43a): order-free, duplicate-free, None when empty."""

import hashlib

import pytest

from payproof.domain.inbox import attachments_fingerprint

A = "a" * 64
B = "b" * 64


def test_no_attachments_has_no_fingerprint() -> None:
    assert attachments_fingerprint([]) is None


def test_fingerprint_ignores_order() -> None:
    assert attachments_fingerprint([A, B]) == attachments_fingerprint([B, A])


def test_fingerprint_ignores_repeated_hashes() -> None:
    assert attachments_fingerprint([A, A]) == attachments_fingerprint([A])


def test_different_attachment_sets_differ() -> None:
    assert attachments_fingerprint([A]) != attachments_fingerprint([B])
    assert attachments_fingerprint([A]) != attachments_fingerprint([A, B])


def test_fingerprint_is_sha256_over_sorted_unique_hashes() -> None:
    expected = hashlib.sha256("\n".join(sorted({A, B})).encode("ascii")).hexdigest()
    assert attachments_fingerprint([B, A, A]) == expected


@pytest.mark.parametrize("bad", ["A" * 64, "a" * 63, "g" * 64, ""])
def test_malformed_attachment_hash_is_rejected(bad: str) -> None:
    with pytest.raises(ValueError):
        attachments_fingerprint([A, bad])
