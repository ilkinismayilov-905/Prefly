"""Smart Upload classification (B-39b): deterministic signals first; an AI suggestion never
decides alone and a disagreement goes to a person. Confidence is never invented."""

import pytest

from payproof.domain.classification import DocKind, KindSource, classify


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("INV-1051.pdf", DocKind.INVOICE),
        ("inv_1051.PDF", DocKind.INVOICE),
        ("hesab-faktura 12.pdf", DocKind.INVOICE),
        ("PO-399.xlsx", DocKind.ORDER),
        ("Sifariş 400.pdf", DocKind.ORDER),
        ("TS-5547.jpg", DocKind.DELIVERY_NOTE),
        ("təhvil-təslim.pdf", DocKind.DELIVERY_NOTE),
        ("Müqavilə əlavəsi.pdf", DocKind.ATTACHMENT),
    ],
)
def test_the_file_name_decides_when_it_names_one_kind(name: str, kind: DocKind) -> None:
    c = classify(name, None)
    assert (c.kind, c.source) == (kind, KindSource.FILE_NAME)


def test_words_inside_other_words_are_not_signals() -> None:
    assert classify("report.pdf", None).kind == DocKind.UNKNOWN  # "po" inside "report"
    assert classify("statistics.pdf", None).kind == DocKind.UNKNOWN  # "ts" inside


def test_the_title_of_the_text_decides_when_the_name_is_silent() -> None:
    c = classify("scan_0001.pdf", "HESAB-FAKTURA\nSifariş №: PO-328\nYekun: 100,00 AZN")
    assert (c.kind, c.source) == (DocKind.INVOICE, KindSource.TEXT)


def test_the_body_does_not_classify_only_the_title() -> None:
    # an invoice quotes its order lower down: that is not an order
    text = "\n".join(["Şirkət", "Ünvan", "Tel", "Sifariş PO-1"])
    assert classify("scan.pdf", text).kind == DocKind.UNKNOWN


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("INV-PO-1.pdf", None),  # two kinds in the name
        ("INV-1.pdf", "TƏHVİL-TƏSLİM AKTI"),  # name and title disagree
    ],
)
def test_conflicting_signals_are_unknown(name: str, text: str | None) -> None:
    c = classify(name, text)
    assert (c.kind, c.source) == (DocKind.UNKNOWN, None)


def test_an_ai_suggestion_never_decides_alone() -> None:
    c = classify("scan.pdf", None, suggested=DocKind.INVOICE)
    assert (c.kind, c.suggested) == (DocKind.UNKNOWN, DocKind.INVOICE)


def test_an_ai_suggestion_that_disagrees_sends_the_file_to_a_person() -> None:
    c = classify("INV-1.pdf", None, suggested=DocKind.ORDER)
    assert c.kind == DocKind.UNKNOWN
    agreed = classify("INV-1.pdf", None, suggested=DocKind.INVOICE)
    assert (agreed.kind, agreed.source) == (DocKind.INVOICE, KindSource.FILE_NAME)


def test_confidence_is_not_invented() -> None:
    assert classify("INV-1.pdf", None).confidence is None
