"""HTTP shape of GET /v1/packages/{id} (openapi: PackageDetail and its parts)."""

import datetime as dt
import uuid
from decimal import Decimal
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    model_serializer,
)

from payproof.domain.enums import CheckOutcome, Currency, DocumentStatus, PackageStatus, TaskStatus
from payproof.schemas.auth import UserRef
from payproof.schemas.packages import Blocker, CustomerRef, Money, PackageRef


class ContractVersion(BaseModel):
    id: uuid.UUID
    version: int
    status: str
    effective_from: dt.date
    effective_to: dt.date | None = None  # omitted (not null) while the contract is open-ended
    sha256: str
    filename: str
    content_type: str
    created_at: dt.datetime

    @model_serializer(mode="wrap")
    def _omit_open_end(self, handler: SerializerFunctionWrapHandler) -> Any:
        data = handler(self)
        if isinstance(data, dict) and data.get("effective_to") is None:
            data.pop("effective_to", None)
        return data


class ContractReviewItem(BaseModel):
    id: uuid.UUID
    contract_id: uuid.UUID
    reason: str
    kind: str | None = None  # omitted (not null) when the item is not tied to a clause kind
    value: str
    status: Literal["OPEN", "ACCEPTED", "DISMISSED"]
    created_at: dt.datetime
    page: int | None = None
    quote: str | None = None
    proposed_value: str | None = None
    impact_packages: int | None = Field(default=None, ge=0)
    decision_note: str | None = None
    decided_at: dt.datetime | None = None

    @model_serializer(mode="wrap")
    def _omit_absent_optionals(self, handler: SerializerFunctionWrapHandler) -> Any:
        data = handler(self)
        if isinstance(data, dict):
            for key in (
                "kind",
                "page",
                "quote",
                "proposed_value",
                "impact_packages",
                "decision_note",
                "decided_at",
            ):
                if data.get(key) is None:
                    data.pop(key, None)
        return data


class RequirementSet(BaseModel):
    id: uuid.UUID
    version: int
    require_po: bool
    require_delivery: bool
    require_signature: bool
    tolerance: str  # "0.01"
    price_tolerance: str | None = None  # "0.05"; omitted (not null) when absent = exact match
    payment_term_days: int | None = None  # omitted when absent (no agreed term)
    effective_from: dt.date
    approved_by: UserRef
    reason: str
    created_at: dt.datetime

    @model_serializer(mode="wrap")
    def _omit_absent_optionals(self, handler: SerializerFunctionWrapHandler) -> Any:
        data = handler(self)
        if isinstance(data, dict):
            for key in ("price_tolerance", "payment_term_days"):
                if data.get(key) is None:
                    data.pop(key, None)
        return data

    @staticmethod
    def ratio(value: Decimal | None) -> str | None:
        return None if value is None else f"{value:.2f}"


class MatchCandidate(BaseModel):
    order_id: uuid.UUID
    po_number: str
    order_date: dt.date
    total: Money
    reason: str


class LinkedOrder(BaseModel):
    order_id: uuid.UUID
    po_number: str


class OrderLink(BaseModel):
    confirmed: bool
    order_id: uuid.UUID | None
    order_po: str | None
    method: Literal["exact_id", "human"] | None
    confirmed_by: UserRef | None
    candidates: list[MatchCandidate]
    orders: list[LinkedOrder]  # S-37: every linked order, the primary (`order_id`) first


class DocumentVersion(BaseModel):
    id: uuid.UUID
    version_no: int
    file_name: str
    source_kind: Literal["pdf", "scan", "spreadsheet"]
    status: DocumentStatus
    sha256: str
    uploaded_by: UserRef
    uploaded_at: dt.datetime
    package_version_at_upload: int


class Document(BaseModel):
    id: uuid.UUID
    type: Literal["invoice", "order", "delivery"]
    current: DocumentVersion
    history: list[DocumentVersion]  # newest first


class Evidence(BaseModel):
    document_version_id: uuid.UUID
    page: int
    quote: str
    bbox: list[float] | None


class ExtractedField(BaseModel):
    id: uuid.UUID
    document_version_id: uuid.UUID
    field_path: str
    label: str
    raw_value: str | None
    value: str | None
    review_status: Literal["EXTRACTED", "REVIEW_REQUIRED", "CORRECTED"]
    evidence: Evidence | None
    source_type: Literal["pdf_text", "ocr", "llm", "mock", "manual"]
    adapter_version: str | None
    # B-36: no calibration exists, so nothing is ever served here ("Qiymətləndirilməyib");
    # typed None so a model's own probability cannot leak out (extraction-quality.md)
    confidence: None
    review_reason: (
        Literal["UNREADABLE", "MISSING_EVIDENCE", "CONTRADICTORY", "PROVIDER_ERROR"] | None
    )
    previous_value: str | None
    corrected_by: UserRef | None
    correction_reason: str | None


class ComparisonCell(BaseModel):
    value: str | None
    currency: Currency | None = None
    state: Literal["ok", "mismatch", "unknown", "empty"]
    field_id: uuid.UUID | None = None
    evidence: Evidence | None = None


class ComparisonRow(BaseModel):
    key: str
    group: str | None
    label: str
    invoice: ComparisonCell
    order: ComparisonCell
    delivery: ComparisonCell


class Comparison(BaseModel):
    rows: list[ComparisonRow]


class CheckResult(BaseModel):
    rule_id: str
    title: str
    outcome: CheckOutcome
    cascade: bool
    message: str
    evidence: list[Evidence]
    fix_hint: str | None
    data: dict[str, Any]


class CheckSummary(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    pass_: int = Field(alias="pass")  # `pass` is a Python keyword
    fail: int
    unknown: int
    not_applicable: int
    blocking: list[Blocker]


class ApprovalRecord(BaseModel):
    id: uuid.UUID
    package_version: int
    requirement_set_version: int
    approver: UserRef
    approved_at: dt.datetime
    valid: bool
    invalidated_reason: str | None
    invalidated_at: dt.datetime | None


class ExportFile(BaseModel):
    document_version_id: uuid.UUID
    type: Literal["invoice", "order", "delivery"]
    file_name: str


class ExportRecord(BaseModel):
    id: uuid.UUID
    package_version: int
    requirement_set_version: int
    created_by: UserRef
    created_at: dt.datetime
    files: list[ExportFile]


class Task(BaseModel):
    id: uuid.UUID
    number: str
    package: PackageRef
    rule_id: str
    assignee: UserRef
    step: str
    due_date: dt.date
    status: TaskStatus
    comment: str | None
    created_at: dt.datetime
    created_by: UserRef
    resolved_at: dt.datetime | None


class PackagePermissions(BaseModel):
    can_edit: bool
    can_manage_tasks: bool
    can_approve: bool
    can_export: bool
    can_delete: bool


class PackageDetail(BaseModel):
    id: uuid.UUID
    invoice_number: str | None
    version: int
    status: PackageStatus
    processing: bool
    customer: CustomerRef
    invoice_date: dt.date | None
    owner: UserRef
    created_at: dt.datetime
    updated_at: dt.datetime
    total: Money | None
    requirement_set: RequirementSet
    link: OrderLink
    documents: list[Document]
    fields: list[ExtractedField]
    comparison: Comparison
    checks: list[CheckResult]
    summary: CheckSummary
    current_approval: ApprovalRecord | None
    approvals: list[ApprovalRecord]
    exports: list[ExportRecord]
    tasks: list[Task]
    permissions: PackagePermissions


class AllocationLine(BaseModel):
    """One order line's quantities (strings, 3 decimals); `remaining` never below 0."""

    order_id: uuid.UUID
    po_number: str
    order_line_id: uuid.UUID
    product_code: str
    unit: str | None
    ordered: str
    received: str
    previously_invoiced: str
    currently_allocated: str
    remaining: str


class AllocationView(BaseModel):
    package_version: int
    lines: list[AllocationLine]
