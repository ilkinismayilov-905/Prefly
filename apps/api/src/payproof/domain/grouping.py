"""Smart Upload grouping proposals (B-39b) — proposals only, a person confirms each group.

Every invoice is its own group: several invoices are never merged into one package. An order
or delivery note joins an invoice only when it matches exactly one (same PO number, or the
extraction provider places both in one document set); otherwise it waits for a person.
What a group still lacks: `domain.requirements.missing`."""

import uuid
from dataclasses import dataclass
from enum import StrEnum

from payproof.domain.classification import DocKind

JOINING = (DocKind.ORDER, DocKind.DELIVERY_NOTE)


class LinkReason(StrEnum):
    PO_NUMBER = "PO_NUMBER"
    AI_SUGGESTION = "AI_SUGGESTION"


class Unassigned(StrEnum):
    NOT_CLASSIFIED = "NOT_CLASSIFIED"
    UNKNOWN_KIND = "UNKNOWN_KIND"
    ATTACHMENT = "ATTACHMENT"
    NO_MATCH = "NO_MATCH"
    AMBIGUOUS = "AMBIGUOUS"


class CustomerReason(StrEnum):
    VOEN = "VOEN"
    NAME = "NAME"
    AI_SUGGESTION = "AI_SUGGESTION"


@dataclass(frozen=True)
class FileFacts:
    file_id: uuid.UUID
    kind: DocKind | None  # None: not classified yet
    po_number: str | None
    set_hint: str | None  # document set suggested by the extraction provider


@dataclass(frozen=True)
class Link:
    file_id: uuid.UUID
    kind: DocKind
    reason: LinkReason


@dataclass(frozen=True)
class Group:
    invoice: FileFacts
    links: tuple[Link, ...]


@dataclass(frozen=True)
class CustomerHit:
    customer_id: uuid.UUID
    reason: CustomerReason


def _reason(f: FileFacts, inv: FileFacts) -> LinkReason | None:
    if f.po_number and f.po_number == inv.po_number:
        return LinkReason.PO_NUMBER
    if f.set_hint and f.set_hint == inv.set_hint:
        return LinkReason.AI_SUGGESTION
    return None


def group(files: list[FileFacts]) -> tuple[list[Group], list[tuple[uuid.UUID, Unassigned]]]:
    invoices = [f for f in files if f.kind == DocKind.INVOICE]
    links: dict[uuid.UUID, list[Link]] = {f.file_id: [] for f in invoices}
    unassigned: list[tuple[uuid.UUID, Unassigned]] = []
    for f in files:
        if f.kind is None:
            unassigned.append((f.file_id, Unassigned.NOT_CLASSIFIED))
        elif f.kind == DocKind.UNKNOWN:
            unassigned.append((f.file_id, Unassigned.UNKNOWN_KIND))
        elif f.kind == DocKind.ATTACHMENT:
            unassigned.append((f.file_id, Unassigned.ATTACHMENT))
        elif f.kind in JOINING:
            hits = [(inv, r) for inv in invoices if (r := _reason(f, inv))]
            if len(hits) == 1:
                inv, reason = hits[0]
                links[inv.file_id].append(Link(f.file_id, f.kind, reason))
            else:
                why = Unassigned.AMBIGUOUS if hits else Unassigned.NO_MATCH
                unassigned.append((f.file_id, why))
    return [Group(inv, tuple(links[inv.file_id])) for inv in invoices], unassigned


def propose_customer(
    hits: tuple[CustomerHit, ...],
) -> tuple[uuid.UUID | None, dict[uuid.UUID, tuple[CustomerReason, ...]]]:
    """One customer only when every piece of evidence names the same one."""
    candidates: dict[uuid.UUID, tuple[CustomerReason, ...]] = {}
    for h in hits:
        if h.reason not in candidates.get(h.customer_id, ()):
            candidates[h.customer_id] = (*candidates.get(h.customer_id, ()), h.reason)
    chosen = next(iter(candidates)) if len(candidates) == 1 else None
    return chosen, candidates
