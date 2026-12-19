"""Identifiers of an intake file (B-39b): deterministic, nothing guessed."""

import datetime as dt

from payproof.domain.identifiers import Identifiers, identifiers


def test_identifiers_from_name_and_text() -> None:
    text = "Hesab-faktura № INV-1051\nTarix: 07.11.2026\nAlıcı VÖEN: 1305884421\nPO-399"
    ids = identifiers("INV-1051.pdf", text)
    assert ids.invoice_number == "INV-1051"
    assert ids.po_number == "PO-399"
    assert ids.issued_on == dt.date(2026, 11, 7)
    assert ids.voens == ("1305884421",)


def test_no_text_means_only_what_the_name_says() -> None:
    ids = identifiers("PO-399.xlsx", None)
    assert ids == Identifiers(invoice_number=None, po_number="PO-399", issued_on=None, voens=())


def test_an_impossible_date_is_not_read() -> None:
    assert identifiers("x.pdf", "Tarix: 31.02.2026 / 2026-11-07").issued_on == dt.date(2026, 11, 7)
