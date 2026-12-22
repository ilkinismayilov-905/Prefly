"""All ORM models; importing this package registers every table on `Base.metadata`."""

# the tenant guard is a Session event: anyone who can query models must also get the guard
from payproof.repositories import base as _tenant_guard  # noqa: F401
from payproof.repositories.models.allocations import Allocation
from payproof.repositories.models.approvals import ApprovalRecord, ExportRecord
from payproof.repositories.models.audit import AuditEvent
from payproof.repositories.models.comments import Comment, CommentRevision
from payproof.repositories.models.contract_reviews import ContractReviewItem
from payproof.repositories.models.contracts import CustomerContract
from payproof.repositories.models.customers import Customer, RequirementSet
from payproof.repositories.models.decisions import PackageDecision
from payproof.repositories.models.documents import Document, DocumentVersion
from payproof.repositories.models.duplicates import DuplicateDismissal
from payproof.repositories.models.extraction import (
    DeliveryNote,
    DeliveryNoteLine,
    ExtractedInvoice,
    ExtractedInvoiceLine,
)
from payproof.repositories.models.fields import EvidenceRef, ExtractedField
from payproof.repositories.models.identity import Company, Membership, User
from payproof.repositories.models.imports import ImportBatch, ImportBatchItem
from payproof.repositories.models.inbox import InboundAttachment, InboxAlias, InboxMessage
from payproof.repositories.models.intake import UploadSession, UploadSessionFile
from payproof.repositories.models.orders import Order, OrderLine
from payproof.repositories.models.packages import InvoicePackage, PackageOrder
from payproof.repositories.models.receivables import Receivable, ReceivableEntry
from payproof.repositories.models.system import IdempotencyKey, Job, Notification
from payproof.repositories.models.tasks import ResolutionTask
from payproof.repositories.models.validation import CheckResult, ValidationRun

__all__ = [
    "Allocation",
    "ApprovalRecord",
    "AuditEvent",
    "CheckResult",
    "Comment",
    "CommentRevision",
    "Company",
    "ContractReviewItem",
    "Customer",
    "CustomerContract",
    "DeliveryNote",
    "DeliveryNoteLine",
    "Document",
    "DocumentVersion",
    "DuplicateDismissal",
    "EvidenceRef",
    "ExportRecord",
    "ExtractedField",
    "ExtractedInvoice",
    "ExtractedInvoiceLine",
    "IdempotencyKey",
    "ImportBatch",
    "ImportBatchItem",
    "InboundAttachment",
    "InboxAlias",
    "InboxMessage",
    "InvoicePackage",
    "Job",
    "Membership",
    "Notification",
    "Order",
    "OrderLine",
    "PackageDecision",
    "PackageOrder",
    "Receivable",
    "ReceivableEntry",
    "RequirementSet",
    "ResolutionTask",
    "UploadSession",
    "UploadSessionFile",
    "User",
    "ValidationRun",
]
