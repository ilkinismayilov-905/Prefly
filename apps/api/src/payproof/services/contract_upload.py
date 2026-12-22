"""Upload customer contract PDFs, version them, and route clauses for review."""

import asyncio
import datetime as dt
import uuid
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import Conflict, InvalidInput, NotFound, UnsupportedFileType
from payproof.core.i18n import Msg
from payproof.extraction.contract_clauses import extract_clauses
from payproof.extraction.pdf import pdf_pages
from payproof.repositories.models import Customer
from payproof.repositories.models.contracts import CustomerContract
from payproof.services import files
from payproof.services.audit import record
from payproof.services.contract_reviews import record_review_items


class ContractStorage(Protocol):
    async def put(self, key: str, data: bytes, mime: str) -> None: ...


async def upload_contract(
    session: AsyncSession,
    storage: ContractStorage,
    *,
    actor_id: uuid.UUID,
    company_id: uuid.UUID,
    customer_id: uuid.UUID,
    data: bytes,
    filename: str,
    effective_from: dt.date,
    effective_to: dt.date | None = None,
    today: dt.date | None = None,
) -> CustomerContract:
    info = files.inspect(data)
    if info.source_kind != "pdf":
        raise UnsupportedFileType(Msg("Yalnız PDF qəbul olunur.", "Only PDF files are accepted."))
    if effective_to is not None and effective_to <= effective_from:
        raise InvalidInput(
            Msg("Bitmə tarixi başlama tarixindən sonra olmalıdır.", "Invalid effective_to date."),
            {"fields": {"effective_to": "must_be_after_effective_from"}},
        )
    customer = await session.scalar(
        select(Customer)
        .where(Customer.id == customer_id, Customer.company_id == company_id)
        .with_for_update()
    )
    if customer is None:
        raise NotFound
    scope = (CustomerContract.company_id == company_id, CustomerContract.customer_id == customer_id)
    dup = await session.scalar(
        select(CustomerContract).where(*scope, CustomerContract.sha256 == info.sha256)
    )
    if dup is not None:
        raise Conflict(
            Msg("Bu müqavilə artıq yüklənib.", "This contract has already been uploaded."),
            {"contract_id": str(dup.id), "version": dup.version},
        )
    max_ver = await session.scalar(select(func.max(CustomerContract.version)).where(*scope))
    version = (max_ver or 0) + 1
    active = (
        await session.scalars(
            select(CustomerContract).where(*scope, CustomerContract.status == "ACTIVE")
        )
    ).all()
    for row in active:
        row.status = "SUPERSEDED"
    key = f"contracts/{company_id}/{customer_id}/{info.sha256}.pdf"
    await storage.put(key, data, "application/pdf")
    if active:
        await session.flush()
    contract = CustomerContract(
        company_id=company_id,
        customer_id=customer_id,
        version=version,
        status="ACTIVE",
        effective_from=effective_from,
        effective_to=effective_to,
        storage_key=key,
        sha256=info.sha256,
        filename=filename,
        content_type="application/pdf",
        uploaded_by=actor_id,
    )
    session.add(contract)
    await session.flush()
    candidates = extract_clauses(await asyncio.to_thread(pdf_pages, data))
    ref = today if today is not None else dt.datetime.now(dt.UTC).date()
    await record_review_items(
        session,
        company_id=company_id,
        customer_id=customer_id,
        contract_id=contract.id,
        candidates=candidates,
        reference=ref,
        effective_to=effective_to,
    )
    await record(
        session,
        actor_id=actor_id,
        action="contract.uploaded",
        message=f"Contract v{version} uploaded",
        object_type="customer_contract",
        object_id=contract.id,
        company_id=company_id,
        detail={
            "customer_id": str(customer_id),
            "version": version,
            "sha256": info.sha256,
            "filename": filename,
        },
    )
    await session.commit()
    return contract
