"""A new package from a document set (invoice required): stored files, version 1 of each
document, the package PROCESSING until the `create_package` job has extracted them all."""

import datetime as dt
import hashlib
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import NOT_A_MEMBER, CustomerArchived, InvalidInput, NotFound
from payproof.core.i18n import Msg
from payproof.core.ids import uuid7
from payproof.domain.duplicate_norm import normalize_number
from payproof.domain.duplicates import Identity, Reason
from payproof.extraction.mock import newset_for
from payproof.repositories.models import (
    Customer,
    Document,
    DocumentVersion,
    InvoicePackage,
    Membership,
)
from payproof.services import duplicates, files, idempotency
from payproof.services.audit import record
from payproof.services.duplicates import DuplicateInvoice
from payproof.services.upload import LABEL, clean_name
from payproof.storage.s3 import Storage
from payproof.worker.queue import PostgresQueue

ENDPOINT = "createPackage"
__all__ = ["DuplicateInvoice", "NewFile", "create_package"]  # DuplicateInvoice: B-35b moved it


@dataclass(frozen=True)
class NewFile:
    doc_type: str  # invoice | order | delivery
    name: str
    data: bytes


async def _matches(session: AsyncSession, pkg: InvoicePackage, sha: str) -> list[dict[str, Any]]:
    """DuplicateMatch dicts of the package about to be written (not in the session yet)."""
    new = Identity(
        customer_id=pkg.customer_id, seller_voen=None, buyer_voen=None,
        number=pkg.invoice_number, issued_on=pkg.invoice_date, total=None,
        currency=pkg.currency, sha256=sha, package_id=None, version_no=None,
    )  # fmt: skip
    return await duplicates.matches_for_new(session, new)


def _duplicate(number: str, matches: list[dict[str, Any]]) -> DuplicateInvoice:
    return DuplicateInvoice(
        Msg(
            f"{number} bu müştəri üçün artıq mövcuddur.",
            f"{number} already exists for this customer.",
        ),
        {"matches": matches},
    )


async def create_package(
    session: AsyncSession,
    storage: Storage,
    *,
    actor_id: uuid.UUID,
    customer_id: uuid.UUID,
    owner_id: uuid.UUID,
    uploads: list[NewFile],
    key: uuid.UUID,
    commit: bool = True,  # False: the caller adds its own rows, then commits (B-39b intake)
) -> tuple[int, dict[str, str]]:
    checked = [(f, files.inspect(f.data), clean_name(f.name)) for f in uploads]
    files_part = "|".join(f"{f.doc_type}:{name}:{i.sha256}" for f, i, name in checked)
    digest = hashlib.sha256(f"{customer_id}|{owner_id}|{files_part}".encode()).hexdigest()
    if replay := await idempotency.claim(
        session, endpoint=ENDPOINT, key=key, request_hash=digest, actor_id=actor_id
    ):
        return replay.status_code, replay.body
    customer = await session.scalar(select(Customer).where(Customer.id == customer_id))
    if customer is None:
        raise NotFound
    if customer.archived_at is not None:
        raise CustomerArchived
    owner = await session.scalar(
        select(Membership.id).where(
            Membership.user_id == owner_id,
            Membership.company_id == customer.company_id,  # memberships are not tenant-guarded
            Membership.active.is_(True),
        )
    )
    if owner is None:
        raise InvalidInput(NOT_A_MEMBER, {"fields": {"owner_id": "?"}})
    invoice, sha = next((name, i.sha256) for f, i, name in checked if f.doc_type == "invoice")
    # shortcut: the invoice number is known up front only for the demo sets (AI_PROVIDER=mock);
    # with real extraction it arrives with the job, and the duplicate check moves there
    demo = newset_for(invoice)
    number = demo["invoice_number"] if demo else None
    pkg = InvoicePackage(
        company_id=customer.company_id, customer_id=customer.id, owner_id=owner_id,
        invoice_number=number, invoice_number_norm=normalize_number(number),
        currency=demo["currency"] if demo else None,
        invoice_date=dt.date.fromisoformat(demo["invoice_date"]) if demo else None,
        processing=True,
    )  # fmt: skip
    if number:
        matches = await _matches(session, pkg, sha)
        if any(Reason.SAME_NUMBER_AND_CUSTOMER in m["reasons"] for m in matches):
            raise _duplicate(number, matches)
    try:
        async with session.begin_nested():  # a lost race undoes only this insert
            session.add(pkg)
            await session.flush()
    except IntegrityError as exc:
        if "uq_invoice_packages_live_invoice_number" not in str(exc.orig):
            raise
        # a parallel request committed the same (normalised) number first: the index decides
        raise _duplicate(number or "", await _matches(session, pkg, sha)) from None
    await record(
        session, actor_id=actor_id, action="package.created",
        message=f"{number or invoice} · {customer.name}", package=pkg,
    )  # fmt: skip
    for f, info, name in checked:
        doc = Document(company_id=pkg.company_id, package_id=pkg.id, type=f.doc_type)
        session.add(doc)
        await session.flush()
        vid = uuid7()
        storage_key = f"{pkg.company_id}/{pkg.id}/{vid}"
        await storage.put(storage_key, f.data, info.mime)
        session.add(
            DocumentVersion(
                id=vid, company_id=pkg.company_id, document_id=doc.id, version_no=1,
                file_name=name, storage_key=storage_key, sha256=info.sha256, mime=info.mime,
                size=len(f.data), pages=info.pages, source_kind=info.source_kind,
                uploaded_by=actor_id, package_version_at_upload=1,
            )
        )  # fmt: skip
        await session.flush()
        await record(
            session, actor_id=actor_id, action="document.uploaded",
            message=f"{LABEL[f.doc_type]}: {name} (sənəd v1)",
            object_type="document_version", object_id=vid, package=pkg,
        )  # fmt: skip
    job = await PostgresQueue().enqueue(
        session, company_id=pkg.company_id, kind="create_package",
        payload={"package_id": str(pkg.id)},
    )  # fmt: skip
    body = {"job_id": str(job.id), "package_id": str(pkg.id)}
    await idempotency.complete(session, endpoint=ENDPOINT, key=key, status_code=202, body=body)
    if commit:
        await session.commit()
    return 202, body
