"""HTTP schemas for receivables and ledger entries (openapi 0.24.0)."""

import datetime as dt
import uuid
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, SerializerFunctionWrapHandler, model_serializer

from payproof.domain.enums import Currency
from payproof.domain.receivables import EntryKind, PaidState
from payproof.schemas.packages import CustomerRef, Money, PackageRef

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


class ReceivableRow(BaseModel):
    id: uuid.UUID
    package: PackageRef
    customer: CustomerRef
    amount: Money
    balance: Money
    paid_state: PaidState
    due_date: dt.date | None = None
    overdue_days: int | None = None
    aging_bucket: str

    @model_serializer(mode="wrap")
    def _serialize(self, handler: SerializerFunctionWrapHandler) -> Any:
        return _omit_nulls(handler(self), ("due_date", "overdue_days"))


class ReceivableTotal(BaseModel):
    currency: Currency
    count: int
    amount: Money
    balance: Money
    overdue_balance: Money


class ReceivableReport(BaseModel):
    items: list[ReceivableRow]
    totals: list[ReceivableTotal]
    total_count: int
    excluded_unknown_due: int
    next_cursor: str | None = None

    @model_serializer(mode="wrap")
    def _serialize(self, handler: SerializerFunctionWrapHandler) -> Any:
        return _omit_nulls(handler(self), ("next_cursor",))


class ReminderPreview(BaseModel):
    status: Literal["DRAFT"]
    subject: str
    body: str
    send_enabled: Literal[False] = False
