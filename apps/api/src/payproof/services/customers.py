"""Customer profile (B-34a): create, edit, archive/restore, history and a rule-set preview.
VÖEN is not unique: a duplicate within the company is a warning the user confirms. Archive is a
soft flag — packages, rule sets and audit stay; an archived customer is read-only."""

import datetime as dt
import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.errors import CustomerArchived, DuplicateVoen, InvalidInput, NotFound
from payproof.core.i18n import Msg
from payproof.repositories.customers import CustomerRepository
from payproof.repositories.models import (
    Customer,
)
from payproof.services.audit import record
from payproof.services.customer_insight import _diff

PROFILE = (
    "name",
    "voen",
    "external_id",
    "contact_name",
    "contact_phone",
    "finance_email",
    "payment_term_days",
)
EXTERNAL_ID_TAKEN = {"fields": {"external_id": "artıq istifadə olunur"}}
EXTERNAL_ID_MSG = Msg(
    "Bu xarici ID artıq başqa müştəridədir.", "This external ID belongs to another customer."
)


async def _voen_check(
    repo: CustomerRepository, voen: str, *, other_than: uuid.UUID | None, confirmed: bool
) -> None:
    if confirmed:
        return
    if existing := await repo.with_voen(voen, other_than=other_than):
        raise DuplicateVoen(
            details={"existing": [{"id": str(c.id), "name": c.name} for c in existing]}
        )


async def _flush(session: AsyncSession) -> None:
    try:
        async with session.begin_nested():  # a lost external_id race is a field error, not a 500
            await session.flush()
    except IntegrityError as exc:
        raise InvalidInput(EXTERNAL_ID_MSG, EXTERNAL_ID_TAKEN) from exc


async def _get(repo: CustomerRepository, customer_id: uuid.UUID) -> Customer:
    customer = await repo.locked(customer_id)
    if customer is None:  # another company's customer is invisible
        raise NotFound
    return customer


async def ensure_active(session: AsyncSession, customer_id: uuid.UUID) -> Customer:
    """Locks the customer for the rest of the transaction; archived → 409 CUSTOMER_ARCHIVED."""
    customer = await _get(CustomerRepository(session), customer_id)
    if customer.archived_at is not None:
        raise CustomerArchived
    return customer


async def create(
    session: AsyncSession, *, actor_id: uuid.UUID, fields: Mapping[str, Any], confirm: bool
) -> Customer:
    repo = CustomerRepository(session)
    if not fields.get("external_id"):
        fields = {**fields, "external_id": f"MAN-{uuid.uuid4().hex[:10].upper()}"}
    await _voen_check(repo, fields["voen"], other_than=None, confirmed=confirm)
    if await repo.external_id_taken(fields["external_id"], other_than=None):
        raise InvalidInput(EXTERNAL_ID_MSG, EXTERNAL_ID_TAKEN)
    customer = repo.add(Customer(**{f: fields.get(f) for f in PROFILE}))
    await _flush(session)
    await record(
        session, actor_id=actor_id, action="customer.created",
        message=f"Müştəri əlavə edildi: {customer.name}",
        object_type="customer", object_id=customer.id,
        detail={"changes": [c.__dict__ for c in _diff(None, customer, PROFILE)]},
    )  # fmt: skip
    await session.commit()
    return customer


async def update(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    customer_id: uuid.UUID,
    fields: Mapping[str, Any],  # only the fields sent
    confirm: bool,
) -> Customer:
    repo = CustomerRepository(session)
    customer = await _get(repo, customer_id)
    if customer.archived_at is not None:
        raise CustomerArchived
    changes = _diff(customer, {**{f: getattr(customer, f) for f in PROFILE}, **fields}, PROFILE)
    if not changes:
        return customer  # nothing to record
    changed = {c.field for c in changes}
    if "voen" in changed:
        await _voen_check(repo, fields["voen"], other_than=customer.id, confirmed=confirm)
    if "external_id" in changed and await repo.external_id_taken(
        fields["external_id"], other_than=customer.id
    ):
        raise InvalidInput(EXTERNAL_ID_MSG, EXTERNAL_ID_TAKEN)
    for f in changed:
        setattr(customer, f, fields[f])
    await _flush(session)
    await record(
        session, actor_id=actor_id, action="customer.updated",
        message=f"{customer.name}: profil yeniləndi ({', '.join(c.field for c in changes)})",
        object_type="customer", object_id=customer.id,
        detail={"changes": [c.__dict__ for c in changes]},
    )  # fmt: skip
    await session.commit()
    return customer


async def set_archived(
    session: AsyncSession, *, actor_id: uuid.UUID, customer_id: uuid.UUID, archived: bool
) -> Customer:
    """Idempotent: a customer already in the wanted state is returned without a new event."""
    customer = await _get(CustomerRepository(session), customer_id)
    if (customer.archived_at is not None) == archived:
        return customer
    customer.archived_at = dt.datetime.now(dt.UTC) if archived else None
    action, message = (
        ("customer.archived", f"Müştəri arxivləndi: {customer.name}")
        if archived
        else ("customer.restored", f"Müştəri bərpa edildi: {customer.name}")
    )
    await session.flush()
    await record(
        session, actor_id=actor_id, action=action, message=message,
        object_type="customer", object_id=customer.id,
    )  # fmt: skip
    await session.commit()
    return customer
