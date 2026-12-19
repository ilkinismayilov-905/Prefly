"""Bulk import (B-40a): the stable import key and the server-side progress counters. B-40b: which
items may be retried, the batch TTL, the claim lease and the error-report kinds."""

import datetime as dt

import pytest

from payproof.domain.import_batch import (
    BATCH_TTL,
    CLAIM_LEASE,
    MAX_ATTEMPTS,
    OPEN,
    PROBLEMS,
    REASON_REQUIRED,
    ItemStatus,
    can_retry,
    expired,
    import_key,
    problem_kind,
    progress,
)

SHA = "a" * 64


def test_the_same_file_under_the_same_name_has_one_key() -> None:
    assert import_key("INV-1.pdf", SHA) == import_key("INV-1.pdf", SHA)
    assert len(import_key("INV-1.pdf", SHA)) == 64


def test_another_name_or_content_is_another_item() -> None:
    assert import_key("INV-1.pdf", SHA) != import_key("INV-2.pdf", SHA)
    assert import_key("INV-1.pdf", SHA) != import_key("INV-1.pdf", "b" * 64)


def test_unicode_forms_of_one_name_are_one_key() -> None:
    assert import_key("Sifari\u015f.pdf", SHA) == import_key("Sifaris\u0327.pdf", SHA)


def test_name_and_content_cannot_be_shifted_into_each_other() -> None:
    assert import_key("ab", "c" * 64) != import_key("a", "b" + "c" * 63)


def test_progress_counts_every_status_once() -> None:
    p = progress(["QUEUED", "PROCESSING", "READY", "READY", "DUPLICATE", "FAILED"])
    assert (p.total, p.queued, p.processing, p.ready, p.duplicate, p.failed) == (6, 1, 1, 2, 1, 1)
    assert (p.needs_review, p.cancelled, p.done, p.finished) == (0, 0, 4, False)
    assert p.state == "PROCESSING"


def test_a_batch_is_complete_when_no_item_is_open() -> None:
    p = progress(["READY", "NEEDS_REVIEW", "CANCELLED"])
    assert (p.done, p.finished, p.state) == (3, True, "COMPLETED")
    assert progress([]).state == "COMPLETED"


def test_open_and_reason_sets() -> None:
    assert {ItemStatus.QUEUED, ItemStatus.PROCESSING} == OPEN
    assert {ItemStatus.DUPLICATE, ItemStatus.NEEDS_REVIEW, ItemStatus.FAILED} == REASON_REQUIRED


# B-40b: recovery


@pytest.mark.parametrize(
    ("status", "reason", "attempts", "stored", "ok"),
    [
        ("FAILED", "PROCESSING_ERROR", 1, True, True),
        ("FAILED", "PROCESSING_ERROR", MAX_ATTEMPTS - 1, True, True),
        ("FAILED", "PROCESSING_ERROR", MAX_ATTEMPTS, True, False),  # the cap holds
        ("FAILED", "PROCESSING_ERROR", 1, False, False),  # its file is gone (TTL)
        ("FAILED", "CORRUPT", 0, False, False),  # a refused file stays refused
        ("FAILED", "PATH_TRAVERSAL", 0, False, False),
        ("READY", None, 1, True, False),  # a success is never processed again
        ("DUPLICATE", "DUPLICATE_INVOICE", 1, True, False),
        ("NEEDS_REVIEW", "NOT_AN_INVOICE", 1, True, False),
        ("QUEUED", None, 0, True, False),
        ("CANCELLED", None, 0, True, False),
    ],
)
def test_only_a_technical_failure_with_its_file_and_attempts_left_is_retried(
    status: str, reason: str | None, attempts: int, stored: bool, ok: bool
) -> None:
    assert can_retry(status, reason, attempts, stored=stored) is ok


def test_a_batch_expires_after_its_ttl() -> None:
    made = dt.datetime(2026, 12, 1, tzinfo=dt.UTC)
    assert not expired(made, made + BATCH_TTL - dt.timedelta(seconds=1))
    assert expired(made, made + BATCH_TTL)


def test_the_lease_outlives_one_job_run() -> None:
    assert CLAIM_LEASE.total_seconds() > 300  # settings.job_timeout_s default


@pytest.mark.parametrize(
    ("status", "reason", "kind"),
    [
        ("FAILED", "PATH_TRAVERSAL", "ARCHIVE_REFUSED"),
        ("FAILED", "EXECUTABLE", "FILE_REFUSED"),
        ("FAILED", "CORRUPT", "FILE_REFUSED"),
        ("FAILED", "PROCESSING_ERROR", "PROCESSING_ERROR"),
        ("DUPLICATE", "DUPLICATE_INVOICE", "DUPLICATE"),
        ("NEEDS_REVIEW", "NOT_AN_INVOICE", "NOT_AN_INVOICE"),
        ("CANCELLED", None, "CANCELLED"),
    ],
)
def test_every_problem_has_a_kind(status: str, reason: str | None, kind: str) -> None:
    assert problem_kind(status, reason) == kind


def test_problems_are_the_terminal_non_successes() -> None:
    assert frozenset(ItemStatus) - PROBLEMS == {*OPEN, ItemStatus.READY}
