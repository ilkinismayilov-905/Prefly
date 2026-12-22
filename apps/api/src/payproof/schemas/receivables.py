"""HTTP schemas for receivables and ledger entries (openapi 0.24.0)."""

import datetime as dt
import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, SerializerFunctionWrapHandler, model_serializer

from payproof.domain.enums import Currency
from payproof.domain.receivables import EntryKind, PaidState
from payproof.schemas.packages import Money

MONEY_PATTERN = r"^-?(0|[1-9][0-9]*)\.[0-9]{2}$"


def _omit_nulls(data: Any, keys: tuple[str, ...]) -> Any:
    if isinstance(data, dict):
        for key in keys:
            if data.get(key) is None:
                data.pop(key, None)
    return data


class ReceivableEntry(BaseModel):
    id: uuid.UUID
    kind: EntryKind
    amount: str
    currency: Currency
    entry_date: dt.date
    reference: str
    note: str | None = None
    reverses_entry_id: uuid.UUID | None = None
    created_at: dt.datetime

    @model_serializer(mode="wrap")
    def _serialize(self, handler: SerializerFunctionWrapHandler) -> Any:
        return _omit_nulls(handler(self), ("note", "reverses_entry_id"))


class Receivable(BaseModel):
    id: uuid.UUID
    package_id: uuid.UUID
    customer_id: uuid.UUID
    amount: Money
    balance: Money
    paid_state: PaidState
    basis_date: dt.date | None = None
    payment_term_days: int | None = None
    due_date: dt.date | None = None
    overdue_days: int | None = None
    entries: list[ReceivableEntry]
    opened_at: dt.datetime

    @model_serializer(mode="wrap")
    def _serialize(self, handler: SerializerFunctionWrapHandler) -> Any:
        return _omit_nulls(
            handler(self), ("basis_date", "payment_term_days", "due_date", "overdue_days")
        )


class ReverseEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference: str = Field(min_length=1, max_length=100)
    note: str | None = Field(default=None, max_length=500)


class RecordPayment(ReverseEntry):
    amount: str = Field(pattern=MONEY_PATTERN)
    currency: Currency
    entry_date: dt.date
