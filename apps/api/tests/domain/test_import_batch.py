"""Bulk import (B-40a): the stable import key and the server-side progress counters."""

from payproof.domain.import_batch import (
    OPEN,
    REASON_REQUIRED,
    ItemStatus,
    import_key,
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
