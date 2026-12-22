"""Customers: profile (MANAGE_CUSTOMERS) and requirement set versions (approver changes them)."""

import datetime as dt
import uuid
from collections.abc import Sequence
from decimal import Decimal
from typing import Annotated, Self

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.api.deps import Member, Session, require
from payproof.core.errors import NotFound
from payproof.domain.permissions import Permission
from payproof.domain.requirements import RuleProposal
from payproof.repositories import package_reads as reads
from payproof.repositories.customers import CustomerRepository
from payproof.repositories.models import (
    ContractReviewItem,
    Customer,
    CustomerContract,
    RequirementSet,
)
from payproof.schemas import detail as d
from payproof.schemas.auth import UserRef
from payproof.services import (
    contract_reviews,
    contract_upload,
    customer_insight,
    files,
    requirements,
)
from payproof.services import customers as customers_service
from payproof.storage.s3 import Storage, get_storage

router = APIRouter(tags=["customers"])
Viewer = Annotated[Member, Depends(require(Permission.VIEW))]
RuleKeeper = Annotated[Member, Depends(require(Permission.MANAGE_REQUIREMENTS))]
ProfileKeeper = Annotated[Member, Depends(require(Permission.MANAGE_CUSTOMERS))]


VOEN = r"^[0-9]{10}$"
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"  # shortcut: no email-validator dependency


class CustomerOut(BaseModel):
    id: uuid.UUID
    name: str
    external_id: str
    voen: str
    # shortcut: null for a customer without a rule set yet; the contract does not say nullable
    current_requirements: d.RequirementSet | None
    contact_name: str | None
    contact_phone: str | None
    finance_email: str | None
    payment_term_days: int | None
    archived_at: dt.datetime | None


class Items[T](BaseModel):
    items: list[T]


class CustomerPatch(BaseModel):
    """openapi CustomerInput: only the fields sent change."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=200)
    voen: str | None = Field(default=None, pattern=VOEN)
    external_id: str | None = Field(default=None, max_length=64)
    contact_name: str | None = Field(default=None, max_length=200)
    contact_phone: str | None = Field(default=None, max_length=40)
    finance_email: str | None = Field(default=None, max_length=254, pattern=EMAIL)
    payment_term_days: int | None = Field(default=None, ge=0, le=365)
    # shortcut: not in the contract's PATCH body yet — the only way to confirm a VÖEN change
    confirm_duplicate_voen: bool = False

    @model_validator(mode="after")
    def _required_stay_set(self) -> Self:
        for f in ("name", "voen", "external_id"):
            if f in self.model_fields_set and getattr(self, f) is None:
                raise ValueError(f"{f} cannot be null")
        return self


class NewCustomer(CustomerPatch):
    name: str = Field(min_length=1, max_length=200)
    voen: str = Field(pattern=VOEN)


class Change(BaseModel):
    field: str
    before: str | None
    after: str | None


class HistoryEvent(BaseModel):
    id: uuid.UUID
    at: dt.datetime
    actor: UserRef | None
    action: str
    changes: list[Change]


class PreviewRules(BaseModel):
    model_config = ConfigDict(extra="forbid")

    require_po: bool
    require_delivery: bool
    require_signature: bool
    tolerance: Decimal = Field(ge=0, le=1, decimal_places=2)
    price_tolerance: Decimal | None = Field(default=None, ge=0, le=1, decimal_places=2)
    effective_from: dt.date


class RequirementPreview(BaseModel):
    changes: list[Change]
    affected_packages: int
    approvals_invalidated: int


class CreateRules(BaseModel):
    model_config = ConfigDict(extra="forbid")

    require_po: bool
    require_delivery: bool
    require_signature: bool
    tolerance: Decimal = Field(ge=0, le=1, decimal_places=2)
    price_tolerance: Decimal | None = Field(default=None, ge=0, le=1, decimal_places=2)
    payment_term_days: int | None = Field(default=None, ge=0, le=365)
    effective_from: dt.date
    reason: str = Field(min_length=10, max_length=500)
    expected_version: int = Field(ge=1)


class AcceptContractReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_version: int = Field(ge=1)
    note: str | None = Field(default=None, max_length=500)


class DismissContractReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = Field(min_length=10, max_length=500)


def _review_out(item: ContractReviewItem, impact: int) -> d.ContractReviewItem:
    # shortcut: impact is the customer's open package count, not per clause kind
    return d.ContractReviewItem(
        id=item.id,
        contract_id=item.contract_id,
        reason=item.reason,
        kind=item.kind,
        value=item.value,
        status=item.status,
        created_at=item.created_at,
        page=item.page,
        quote=item.quote,
        proposed_value=item.proposed_value,
        impact_packages=impact,
        decision_note=item.decision_note,
        decided_at=item.decided_at,
    )


async def _impact(session: AsyncSession, item: ContractReviewItem, member: Member) -> int:
    return await contract_reviews.impact_packages(
        session, item.customer_id, company_id=member.company_id
    )


async def _out(session: AsyncSession, sets: list[RequirementSet]) -> list[d.RequirementSet]:
    users = await reads.owners(session, {s.approved_by for s in sets})

    def ref(user_id: uuid.UUID) -> UserRef:
        user, role = users[user_id]
        return UserRef(id=user.id, full_name=user.full_name, title=user.title, role=role)

    return [
        d.RequirementSet(
            id=s.id,
            version=s.version,
            require_po=s.require_po,
            require_delivery=s.require_delivery,
            require_signature=s.require_signature,
            tolerance=f"{s.tolerance:.2f}",
            price_tolerance=d.RequirementSet.ratio(s.price_tolerance),
            payment_term_days=s.payment_term_days,
            effective_from=s.effective_from,
            approved_by=ref(s.approved_by),
            reason=s.reason,
            created_at=s.created_at,
        )
        for s in sets
    ]


async def _customers(session: AsyncSession, customers: Sequence[Customer]) -> list[CustomerOut]:
    current = [rs for c in customers if (rs := await requirements.latest(session, c.id))]
    by_customer = {
        s.customer_id: o for s, o in zip(current, await _out(session, current), strict=True)
    }
    return [
        CustomerOut(
            **{f: getattr(c, f) for f in customers_service.PROFILE},
            id=c.id,
            archived_at=c.archived_at,
            current_requirements=by_customer.get(c.id),
        )
        for c in customers
    ]


async def _one(session: AsyncSession, customer: Customer) -> CustomerOut:
    [out] = await _customers(session, [customer])
    return out


@router.get("/customers")
async def list_customers(
    session: Session,
    _: Viewer,
    q: Annotated[str | None, Query(max_length=100)] = None,
    include_archived: bool = False,
) -> Items[CustomerOut]:
    found = await CustomerRepository(session).search(q, include_archived=include_archived)
    return Items(items=await _customers(session, found))


@router.post("/customers", status_code=201)
async def create_customer(
    body: NewCustomer, session: Session, member: ProfileKeeper
) -> CustomerOut:
    fields = body.model_dump(exclude={"confirm_duplicate_voen"})
    customer = await customers_service.create(
        session, actor_id=member.user_id, fields=fields, confirm=body.confirm_duplicate_voen
    )
    return await _one(session, customer)


@router.patch("/customers/{customer_id}")
async def update_customer(
    customer_id: uuid.UUID, body: CustomerPatch, session: Session, member: ProfileKeeper
) -> CustomerOut:
    fields = body.model_dump(exclude_unset=True, exclude={"confirm_duplicate_voen"})
    customer = await customers_service.update(
        session, actor_id=member.user_id, customer_id=customer_id, fields=fields,
        confirm=body.confirm_duplicate_voen,
    )  # fmt: skip
    return await _one(session, customer)


@router.post("/customers/{customer_id}/archive")
async def archive_customer(
    customer_id: uuid.UUID, session: Session, member: ProfileKeeper
) -> CustomerOut:
    customer = await customers_service.set_archived(
        session, actor_id=member.user_id, customer_id=customer_id, archived=True
    )
    return await _one(session, customer)


@router.post("/customers/{customer_id}/restore")
async def restore_customer(
    customer_id: uuid.UUID, session: Session, member: ProfileKeeper
) -> CustomerOut:
    customer = await customers_service.set_archived(
        session, actor_id=member.user_id, customer_id=customer_id, archived=False
    )
    return await _one(session, customer)


@router.get("/customers/{customer_id}/history")
async def customer_history(
    customer_id: uuid.UUID, session: Session, _: Viewer
) -> Items[HistoryEvent]:
    items = await customer_insight.history(session, customer_id)
    users = await reads.owners(session, {i.actor_id for i in items if i.actor_id})

    def ref(user_id: uuid.UUID | None) -> UserRef | None:
        if user_id is None or user_id not in users:
            return None
        user, role = users[user_id]
        return UserRef(id=user.id, full_name=user.full_name, title=user.title, role=role)

    return Items(
        items=[
            HistoryEvent(
                id=i.id,
                at=i.at,
                actor=ref(i.actor_id),
                action=i.action,
                changes=[Change(**c.__dict__) for c in i.changes],
            )
            for i in items
        ]
    )


@router.post("/customers/{customer_id}/requirements/preview")
async def preview_rule_set(
    customer_id: uuid.UUID, body: PreviewRules, session: Session, _: RuleKeeper
) -> RequirementPreview:
    proposed = RuleProposal(**body.model_dump())
    p = await customer_insight.preview(session, customer_id, proposed)
    return RequirementPreview(
        changes=[Change(**c.__dict__) for c in p.changes],
        affected_packages=p.affected_packages,
        approvals_invalidated=p.approvals_invalidated,
    )


@router.get("/customers/{customer_id}/contract-reviews")
async def list_contract_reviews(
    customer_id: uuid.UUID, session: Session, _: Viewer
) -> Items[d.ContractReviewItem]:
    if await session.scalar(select(Customer.id).where(Customer.id == customer_id)) is None:
        raise NotFound
    rows = await session.scalars(
        select(ContractReviewItem)
        .where(
            ContractReviewItem.customer_id == customer_id,
            ContractReviewItem.status == "OPEN",
        )
        .order_by(ContractReviewItem.created_at.desc())
    )
    impact = await contract_reviews.impact_packages(session, customer_id, company_id=None)
    return Items(items=[_review_out(r, impact) for r in rows.all()])


@router.post("/contract-reviews/{review_id}/accept")
async def accept_contract_review(
    review_id: uuid.UUID,
    body: AcceptContractReview,
    session: Session,
    member: RuleKeeper,
) -> d.ContractReviewItem:
    item = await contract_reviews.accept_review(
        session,
        actor_id=member.user_id,
        review_id=review_id,
        expected_version=body.expected_version,
        note=body.note,
        company_id=member.company_id,
    )
    return _review_out(item, await _impact(session, item, member))


@router.post("/contract-reviews/{review_id}/dismiss")
async def dismiss_contract_review(
    review_id: uuid.UUID,
    body: DismissContractReview,
    session: Session,
    member: RuleKeeper,
) -> d.ContractReviewItem:
    item = await contract_reviews.dismiss_review(
        session,
        actor_id=member.user_id,
        review_id=review_id,
        note=body.note,
        company_id=member.company_id,
    )
    return _review_out(item, await _impact(session, item, member))


@router.post("/contract-reviews/{review_id}/reopen")
async def reopen_contract_review(
    review_id: uuid.UUID,
    session: Session,
    member: RuleKeeper,
) -> d.ContractReviewItem:
    item = await contract_reviews.reopen_review(
        session,
        actor_id=member.user_id,
        review_id=review_id,
        company_id=member.company_id,
    )
    return _review_out(item, await _impact(session, item, member))


@router.get("/customers/{customer_id}/contracts")
async def list_contracts(
    customer_id: uuid.UUID, session: Session, _: Viewer
) -> Items[d.ContractVersion]:
    if await session.scalar(select(Customer.id).where(Customer.id == customer_id)) is None:
        raise NotFound
    rows = await session.scalars(
        select(CustomerContract)
        .where(CustomerContract.customer_id == customer_id)
        .order_by(CustomerContract.version.desc())
    )
    return Items(
        items=[
            d.ContractVersion(
                id=r.id,
                version=r.version,
                status=r.status,
                effective_from=r.effective_from,
                effective_to=r.effective_to,
                sha256=r.sha256,
                filename=r.filename,
                content_type=r.content_type,
                created_at=r.created_at,
            )
            for r in rows.all()
        ]
    )


@router.post("/customers/{customer_id}/contracts", status_code=201)
async def upload_contract(
    customer_id: uuid.UUID,
    session: Session,
    member: RuleKeeper,
    storage: Annotated[Storage, Depends(get_storage)],
    file: Annotated[UploadFile, File()],
    effective_from: Annotated[dt.date, Form()],
    effective_to: Annotated[dt.date | None, Form()] = None,
) -> d.ContractVersion:
    data = await file.read(files.MAX_BYTES + 1)
    contract = await contract_upload.upload_contract(
        session,
        storage,
        actor_id=member.user_id,
        company_id=member.company_id,
        customer_id=customer_id,
        data=data,
        filename=file.filename or "",
        effective_from=effective_from,
        effective_to=effective_to,
    )
    return d.ContractVersion(
        id=contract.id,
        version=contract.version,
        status=contract.status,
        effective_from=contract.effective_from,
        effective_to=contract.effective_to,
        sha256=contract.sha256,
        filename=contract.filename,
        content_type=contract.content_type,
        created_at=contract.created_at,
    )


@router.get("/customers/{customer_id}/requirements")
async def list_rule_sets(
    customer_id: uuid.UUID, session: Session, _: Viewer
) -> Items[d.RequirementSet]:
    if await session.scalar(select(Customer.id).where(Customer.id == customer_id)) is None:
        raise NotFound
    sets = await session.scalars(
        select(RequirementSet)
        .where(RequirementSet.customer_id == customer_id)
        .order_by(RequirementSet.version.desc())
    )
    return Items(items=await _out(session, list(sets.all())))


@router.post("/customers/{customer_id}/requirements", status_code=201)
async def create_rule_set(
    customer_id: uuid.UUID, body: CreateRules, session: Session, member: RuleKeeper
) -> d.RequirementSet:
    # locks the customer until create_rule_set commits, so an archive cannot slip in between
    await customers_service.ensure_active(session, customer_id)
    rs = await requirements.create_rule_set(
        session,
        actor_id=member.user_id,
        customer_id=customer_id,
        new=requirements.NewRules(**body.model_dump()),
    )
    [out] = await _out(session, [rs])
    return out
