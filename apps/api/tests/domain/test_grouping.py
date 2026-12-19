"""Smart Upload grouping proposals (B-39b): one group per invoice — never merged; an order or
delivery note joins an invoice only on one clear match."""

import uuid

from payproof.domain.classification import DocKind
from payproof.domain.grouping import (
    CustomerHit,
    CustomerReason,
    FileFacts,
    LinkReason,
    Unassigned,
    group,
    propose_customer,
)

C1, C2 = uuid.uuid4(), uuid.uuid4()


def _f(kind: DocKind | None, po: str | None = None, hint: str | None = None) -> FileFacts:
    return FileFacts(uuid.uuid4(), kind, po, hint)


def test_every_invoice_is_its_own_group_even_with_the_same_order() -> None:
    a, b = _f(DocKind.INVOICE, "PO-1"), _f(DocKind.INVOICE, "PO-1")
    order = _f(DocKind.ORDER, "PO-1")
    groups, unassigned = group([a, b, order])
    assert [g.invoice.file_id for g in groups] == [a.file_id, b.file_id]
    assert all(g.links == () for g in groups)  # two candidates: a person decides
    assert unassigned == [(order.file_id, Unassigned.AMBIGUOUS)]


def test_an_order_and_note_join_the_one_invoice_they_match() -> None:
    inv, other = _f(DocKind.INVOICE, "PO-1", "n1"), _f(DocKind.INVOICE, "PO-2")
    order, note = _f(DocKind.ORDER, "PO-1"), _f(DocKind.DELIVERY_NOTE, None, "n1")
    groups, unassigned = group([inv, other, order, note])
    assert unassigned == []
    links = {(li.file_id, li.kind, li.reason) for li in groups[0].links}
    assert links == {
        (order.file_id, DocKind.ORDER, LinkReason.PO_NUMBER),
        (note.file_id, DocKind.DELIVERY_NOTE, LinkReason.AI_SUGGESTION),
    }
    assert groups[1].links == ()


def test_files_that_cannot_join_are_left_to_a_person() -> None:
    inv = _f(DocKind.INVOICE, "PO-1")
    lone = _f(DocKind.ORDER, "PO-9")
    unknown, extra, raw = _f(DocKind.UNKNOWN, "PO-1"), _f(DocKind.ATTACHMENT), _f(None)
    groups, unassigned = group([inv, lone, unknown, extra, raw])
    assert groups[0].links == ()  # an UNKNOWN file never joins, even with the same PO
    assert dict(unassigned) == {
        lone.file_id: Unassigned.NO_MATCH,
        unknown.file_id: Unassigned.UNKNOWN_KIND,
        extra.file_id: Unassigned.ATTACHMENT,
        raw.file_id: Unassigned.NOT_CLASSIFIED,
    }


def test_without_an_invoice_there_is_no_group() -> None:
    order = _f(DocKind.ORDER, "PO-1")
    assert group([order]) == ([], [(order.file_id, Unassigned.NO_MATCH)])


def test_one_customer_is_proposed_only_when_all_evidence_agrees() -> None:
    hits = (CustomerHit(C1, CustomerReason.VOEN), CustomerHit(C1, CustomerReason.NAME))
    chosen, candidates = propose_customer(hits)
    assert chosen == C1
    assert candidates == {C1: (CustomerReason.VOEN, CustomerReason.NAME)}
    split = propose_customer((*hits, CustomerHit(C2, CustomerReason.AI_SUGGESTION)))
    assert split[0] is None and set(split[1]) == {C1, C2}
    assert propose_customer(()) == (None, {})
