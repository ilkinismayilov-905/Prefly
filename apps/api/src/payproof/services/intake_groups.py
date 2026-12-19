"""Smart Upload grouping (B-39b): proposals from the classified files of a session, and a
person's confirmation of one group, handed to the existing package creation pipeline.

Proposals only: one group per invoice (never merged), evidence for each link and customer, and
what is missing — split into "required to create" and "required for approval" by the
customer's current rule set. A confirmation is idempotent per invoice file: its package key
is derived from the file, so a repeat (any client key) replays the first package, never
creates a second; the files are marked with the package in the same transaction."""

import datetime as dt
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, IdempotencyKeyReused, InvalidInput, NotFound
from payproof.core.i18n import Msg
from payproof.domain.classification import DOC_TYPE, DocKind
from payproof.domain.grouping import (
    CustomerHit,
    CustomerReason,
    FileFacts,
    Link,
    Unassigned,
    group,
    propose_customer,
)
from payproof.domain.intake import ScanStatus
from payproof.domain.requirements import Needed, RuleNeeds, Stage, missing
from payproof.repositories.models import Customer, UploadSession, UploadSessionFile
from payproof.services.intake import files_of
from payproof.services.intake_classify import ALREADY_CONFIRMED, classifiable
from payproof.services.package_create import NewFile, create_package
from payproof.services.requirements import latest
from payproof.storage.s3 import Storage

_KEYS = uuid.UUID("6d1f1f5e-39b0-4c55-9a51-0b39b0c0ffee")  # namespace of derived package keys
WRONG_KIND = Msg(
    "Faylın növü bu yerə uyğun deyil — əvvəl növü yoxlayın.",
    "The file's kind does not fit here — check the kind first.",
)
TAKEN = Msg(
    "Bu fayllar artıq başqa paketə ötürülüb.", "These files are already in another package."
)


@dataclass(frozen=True)
class Candidate:
    customer_id: uuid.UUID
    name: str
    reasons: tuple[CustomerReason, ...]


@dataclass(frozen=True)
class GroupProposal:
    invoice_file_id: uuid.UUID
    links: tuple[Link, ...]
    invoice_number: str | None
    po_number: str | None
    invoice_date: dt.date | None
    customer_id: uuid.UUID | None  # proposed only when all evidence agrees
    candidates: list[Candidate]
    rule_set_version: int | None
    missing: list[tuple[Needed, Stage]]
    package_id: uuid.UUID | None  # confirmed


@dataclass(frozen=True)
class Proposal:
    files: list[UploadSessionFile]
    groups: list[GroupProposal]
    unassigned: list[tuple[uuid.UUID, Unassigned]]


def _facts(row: UploadSessionFile) -> FileFacts:
    f = row.facts or {}
    hint = f.get("hint") or {}
    kind = DocKind(row.kind) if row.kind else None
    return FileFacts(row.id, kind, f.get("po_number"), hint.get("set"))


def _hits(row: UploadSessionFile) -> tuple[CustomerHit, ...]:
    return tuple(
        CustomerHit(uuid.UUID(h["customer_id"]), CustomerReason(h["reason"]))
        for h in (row.facts or {}).get("customers", [])
    )


async def _group(
    session: AsyncSession, row: UploadSessionFile, links: tuple[Link, ...], names: dict[Any, str]
) -> GroupProposal:
    f, hint = row.facts or {}, (row.facts or {}).get("hint") or {}
    chosen, found = propose_customer(_hits(row))
    rules = await latest(session, chosen) if chosen else None
    kinds = {li.kind for li in links}
    date = f.get("issued_on") or hint.get("invoice_date")
    return GroupProposal(
        invoice_file_id=row.id, links=links,
        invoice_number=f.get("invoice_number") or hint.get("invoice_number"),
        po_number=f.get("po_number") or hint.get("po_number"),
        invoice_date=dt.date.fromisoformat(date) if date else None,
        customer_id=chosen,
        candidates=[Candidate(c, names[c], r) for c, r in found.items() if c in names],
        rule_set_version=rules.version if rules else None,
        missing=[] if row.package_id else missing(
            customer=chosen is not None, responsible=False,
            order=DocKind.ORDER in kinds, delivery=DocKind.DELIVERY_NOTE in kinds,
            rules=RuleNeeds(rules.require_po, rules.require_delivery) if rules else None,
        ),
        package_id=row.package_id,
    )  # fmt: skip


async def proposal(session: AsyncSession, upload: UploadSession) -> Proposal:
    rows = [r for r in await files_of(session, upload) if r.status == ScanStatus.CLEAN]
    groups, unassigned = group([_facts(r) for r in rows])
    ids = {h.customer_id for r in rows for h in _hits(r)}
    found = await session.scalars(select(Customer).where(Customer.id.in_(ids)))  # tenant-bound
    names = {c.id: c.name for c in found if c.archived_at is None}
    by_id = {r.id: r for r in rows}
    out = [await _group(session, by_id[g.invoice.file_id], g.links, names) for g in groups]
    return Proposal(rows, out, unassigned)


@dataclass(frozen=True)
class Confirmation:
    invoice_file_id: uuid.UUID
    customer_id: uuid.UUID
    owner_id: uuid.UUID  # the responsible person
    order_file_id: uuid.UUID | None = None
    delivery_file_id: uuid.UUID | None = None


async def confirm(
    session: AsyncSession,
    storage: Storage,
    *,
    actor_id: uuid.UUID,
    upload: UploadSession,
    c: Confirmation,
) -> tuple[int, dict[str, str]]:
    """`upload` locked. Only files a person or a deterministic signal typed as exactly this
    kind are accepted — an UNKNOWN or ATTACHMENT file never becomes a package document."""
    rows = {r.id: r for r in await files_of(session, upload)}
    wanted = [(c.invoice_file_id, DocKind.INVOICE), (c.order_file_id, DocKind.ORDER)]
    wanted.append((c.delivery_file_id, DocKind.DELIVERY_NOTE))
    chosen: list[tuple[UploadSessionFile, DocKind]] = []
    for file_id, kind in wanted:
        if file_id is None:
            continue
        row = rows.get(file_id)
        if row is None:
            raise NotFound
        if not classifiable(row) or row.kind != kind:
            raise InvalidInput(WRONG_KIND, {"fields": {kind.value.lower(): row.kind or "null"}})
        chosen.append((row, kind))
    invoice = chosen[0][0]
    if any(r.package_id not in (None, invoice.package_id) for r, _ in chosen):
        raise Conflict(TAKEN, {"reason": ALREADY_CONFIRMED})
    uploads = [
        NewFile(DOC_TYPE[kind], r.file_name, await storage.get(r.storage_key or ""))
        for r, kind in chosen
    ]
    try:
        status, body = await create_package(
            session, storage, actor_id=actor_id, customer_id=c.customer_id,
            owner_id=c.owner_id, uploads=uploads, commit=False,
            key=uuid.uuid5(_KEYS, str(invoice.id)),
        )  # fmt: skip
    except IdempotencyKeyReused:  # the invoice was confirmed with other choices
        details = {"reason": ALREADY_CONFIRMED, "package_id": str(invoice.package_id)}
        raise Conflict(TAKEN, details) from None
    for r, _ in chosen:
        r.package_id = uuid.UUID(body["package_id"])
    await session.commit()
    return status, body
