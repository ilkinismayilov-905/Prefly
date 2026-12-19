"""Bulk import (B-40a): the states of a batch item, why an item did not become a package, the
stable import key and the progress counters. Pure: no I/O.

A batch holds the files of one bulk upload — loose files or the entries of a ZIP. Each item is
one file (or one refused archive) and ends in exactly one terminal state. Counters are always
computed from the items, never stored. An import creates packages only; it never approves or
exports anything. Recovery (B-40b): a technical failure may be retried while attempts are left,
unstarted items may be cancelled, a claim that outlived its lease is taken over, and after the
batch TTL its unstarted items are cancelled and its files purged. Error-report rows are the
PROBLEMS, each grouped by `problem_kind` for its message."""

import datetime as dt
import hashlib
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class ItemStatus(StrEnum):
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    READY = "READY"  # its package was created and handed to the createPackage pipeline
    DUPLICATE = "DUPLICATE"  # the same invoice already lives in a package: none created
    NEEDS_REVIEW = "NEEDS_REVIEW"  # not recognised as an invoice: a person decides
    FAILED = "FAILED"  # refused (scan, unsafe archive) or a technical error
    CANCELLED = "CANCELLED"  # not started, then cancelled (by a person or the batch TTL)


OPEN = frozenset({ItemStatus.QUEUED, ItemStatus.PROCESSING})
REASON_REQUIRED = frozenset({ItemStatus.DUPLICATE, ItemStatus.NEEDS_REVIEW, ItemStatus.FAILED})


class ItemReason(StrEnum):
    """Archive reasons fail the whole archive item — an archive is never partly trusted. A
    refused loose file or archive entry carries its intake scan reason (`domain.intake`)."""

    ARCHIVE_CORRUPT = "ARCHIVE_CORRUPT"
    ARCHIVE_TOO_LARGE = "ARCHIVE_TOO_LARGE"
    EMPTY_ARCHIVE = "EMPTY_ARCHIVE"
    PATH_TRAVERSAL = "PATH_TRAVERSAL"
    SYMLINK = "SYMLINK"
    NESTED_ARCHIVE = "NESTED_ARCHIVE"
    TOO_MANY_FILES = "TOO_MANY_FILES"
    TOTAL_TOO_LARGE = "TOTAL_TOO_LARGE"
    ENTRY_TOO_LARGE = "ENTRY_TOO_LARGE"
    COMPRESSION_RATIO = "COMPRESSION_RATIO"
    TIME_BUDGET = "TIME_BUDGET"
    DUPLICATE_NAME = "DUPLICATE_NAME"
    ENCRYPTED_ENTRY = "ENCRYPTED_ENTRY"
    # processing
    DUPLICATE_INVOICE = "DUPLICATE_INVOICE"
    NOT_AN_INVOICE = "NOT_AN_INVOICE"
    PROCESSING_ERROR = "PROCESSING_ERROR"


@dataclass(frozen=True)
class ArchiveLimits:
    max_archive_bytes: int = 50 * 1024 * 1024  # the ZIP as uploaded (request body ≤ 63 MB)
    max_entries: int = 200
    max_total_bytes: int = 100 * 1024 * 1024  # all entries unpacked, held in memory
    max_entry_bytes: int = 20 * 1024 * 1024  # = files.MAX_BYTES
    max_ratio: int = 100  # unpacked / packed of one entry
    ratio_floor: int = 1024 * 1024  # smaller entries are not judged by their ratio
    time_budget_s: float = 10.0


def import_key(file_name: str, sha256: str) -> str:
    """One key per (sanitized name, content) in a batch: adding the same file again under the
    same name is the same item. Unicode forms of one name are one name."""
    name = unicodedata.normalize("NFC", file_name)
    return hashlib.sha256(f"{sha256}\0{name}".encode()).hexdigest()


@dataclass(frozen=True)
class Progress:
    total: int
    queued: int
    processing: int
    ready: int
    duplicate: int
    needs_review: int
    failed: int
    cancelled: int

    @property
    def done(self) -> int:
        return self.total - self.queued - self.processing

    @property
    def finished(self) -> bool:
        return self.done == self.total

    @property
    def state(self) -> str:
        return "COMPLETED" if self.finished else "PROCESSING"


# B-40b: recovery
MAX_ATTEMPTS = 3  # processing runs of one item, retries and crash re-runs included
# a PROCESSING claim older than this lost its worker; longer than one job run (job_timeout_s)
CLAIM_LEASE = dt.timedelta(minutes=10)
BATCH_TTL = dt.timedelta(days=7)  # then unstarted items are cancelled and the files purged
RETRIABLE = frozenset({ItemReason.PROCESSING_ERROR})  # a refused file stays refused
PROBLEMS = frozenset(ItemStatus) - OPEN - {ItemStatus.READY}  # rows of the error report
ARCHIVE_REASONS = frozenset(ItemReason) - {
    ItemReason.DUPLICATE_INVOICE, ItemReason.NOT_AN_INVOICE, ItemReason.PROCESSING_ERROR
}  # fmt: skip


def can_retry(status: str, reason: str | None, attempts: int, *, stored: bool) -> bool:
    """Only a technical failure whose file is still stored, with attempts left; a success,
    a duplicate, a refused file or an item someone has to look at is never processed again."""
    return (
        status == ItemStatus.FAILED and reason in RETRIABLE and attempts < MAX_ATTEMPTS and stored
    )


def expired(created_at: dt.datetime, now: dt.datetime) -> bool:
    return created_at + BATCH_TTL <= now


def problem_kind(status: str, reason: str | None) -> str:
    """Groups a problem row for its message: ARCHIVE_REFUSED, FILE_REFUSED (intake scan),
    DUPLICATE, NOT_AN_INVOICE, PROCESSING_ERROR or CANCELLED."""
    if status == ItemStatus.CANCELLED:
        return "CANCELLED"
    if reason == ItemReason.DUPLICATE_INVOICE:
        return "DUPLICATE"
    if reason in (ItemReason.NOT_AN_INVOICE, ItemReason.PROCESSING_ERROR):
        return str(reason)
    return "ARCHIVE_REFUSED" if reason in ARCHIVE_REASONS else "FILE_REFUSED"


def progress(statuses: Iterable[str]) -> Progress:
    c = Counter(ItemStatus(s) for s in statuses)
    return Progress(
        total=sum(c.values()), queued=c[ItemStatus.QUEUED], processing=c[ItemStatus.PROCESSING],
        ready=c[ItemStatus.READY], duplicate=c[ItemStatus.DUPLICATE],
        needs_review=c[ItemStatus.NEEDS_REVIEW], failed=c[ItemStatus.FAILED],
        cancelled=c[ItemStatus.CANCELLED],
    )  # fmt: skip
