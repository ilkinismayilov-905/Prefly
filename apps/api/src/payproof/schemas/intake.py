import datetime as dt
import uuid

from pydantic import BaseModel, ConfigDict

from payproof.domain.classification import DocKind, KindSource
from payproof.domain.grouping import CustomerReason, LinkReason, Unassigned
from payproof.domain.intake import ScanReason, ScanStatus
from payproof.domain.requirements import Needed, Stage
from payproof.repositories.models import UploadSession as SessionRow
from payproof.repositories.models import UploadSessionFile as FileRow
from payproof.services.intake_groups import GroupProposal, Proposal


class UploadSessionFile(BaseModel):
    """Metadata and scan outcome only — never the content or a storage link."""

    id: uuid.UUID
    file_name: str
    size_bytes: int
    sha256: str
    detected_mime: str | None
    pages: int | None
    status: ScanStatus
    reason: ScanReason | None
    created_at: dt.datetime

    @classmethod
    def of(cls, row: FileRow) -> "UploadSessionFile":
        return cls(
            id=row.id,
            file_name=row.file_name,
            size_bytes=row.size_bytes,
            sha256=row.sha256,
            detected_mime=row.detected_mime,
            pages=row.pages,
            status=ScanStatus(row.status),
            reason=ScanReason(row.reason) if row.reason else None,
            created_at=row.created_at,
        )


class UploadSessionFileList(BaseModel):
    items: list[UploadSessionFile]

    @classmethod
    def of(cls, rows: list[FileRow]) -> "UploadSessionFileList":
        return cls(items=[UploadSessionFile.of(r) for r in rows])


class UploadClassifiedFile(BaseModel):
    file_id: uuid.UUID
    file_name: str
    kind: DocKind | None
    kind_source: KindSource | None
    suggested_kind: DocKind | None
    confidence: str | None  # never invented: no calibrated estimate exists
    package_id: uuid.UUID | None

    @classmethod
    def of(cls, row: FileRow) -> "UploadClassifiedFile":
        return cls(
            file_id=row.id, file_name=row.file_name,
            kind=DocKind(row.kind) if row.kind else None,
            kind_source=KindSource(row.kind_source) if row.kind_source else None,
            suggested_kind=DocKind(row.suggested_kind) if row.suggested_kind else None,
            confidence=None, package_id=row.package_id,
        )  # fmt: skip


class UploadGroupLink(BaseModel):
    file_id: uuid.UUID
    kind: DocKind
    reason: LinkReason


class UploadCustomerCandidate(BaseModel):
    customer_id: uuid.UUID
    name: str
    reasons: list[CustomerReason]


class UploadMissingItem(BaseModel):
    item: Needed
    stage: Stage


class UploadProposedGroup(BaseModel):
    invoice_file_id: uuid.UUID
    links: list[UploadGroupLink]
    invoice_number: str | None
    po_number: str | None
    invoice_date: dt.date | None
    customer_id: uuid.UUID | None
    customer_candidates: list[UploadCustomerCandidate]
    rule_set_version: int | None
    missing: list[UploadMissingItem]
    package_id: uuid.UUID | None

    @classmethod
    def of(cls, g: GroupProposal) -> "UploadProposedGroup":
        return cls(
            invoice_file_id=g.invoice_file_id,
            links=[UploadGroupLink(file_id=li.file_id, kind=li.kind, reason=li.reason)
                   for li in g.links],
            invoice_number=g.invoice_number, po_number=g.po_number, invoice_date=g.invoice_date,
            customer_id=g.customer_id,
            customer_candidates=[
                UploadCustomerCandidate(customer_id=c.customer_id, name=c.name,
                                        reasons=list(c.reasons))
                for c in g.candidates
            ],
            rule_set_version=g.rule_set_version,
            missing=[UploadMissingItem(item=i, stage=s) for i, s in g.missing],
            package_id=g.package_id,
        )  # fmt: skip


class UploadUnassignedFile(BaseModel):
    file_id: uuid.UUID
    reason: Unassigned


class UploadProposal(BaseModel):
    files: list[UploadClassifiedFile]
    groups: list[UploadProposedGroup]
    unassigned: list[UploadUnassignedFile]

    @classmethod
    def of(cls, p: Proposal) -> "UploadProposal":
        return cls(
            files=[UploadClassifiedFile.of(r) for r in p.files],
            groups=[UploadProposedGroup.of(g) for g in p.groups],
            unassigned=[UploadUnassignedFile(file_id=f, reason=r) for f, r in p.unassigned],
        )


class SetUploadFileKind(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: DocKind


class ConfirmUploadGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invoice_file_id: uuid.UUID
    customer_id: uuid.UUID
    owner_id: uuid.UUID
    order_file_id: uuid.UUID | None = None
    delivery_file_id: uuid.UUID | None = None


class UploadSession(BaseModel):
    id: uuid.UUID
    created_at: dt.datetime
    expires_at: dt.datetime

    @classmethod
    def of(cls, row: SessionRow) -> "UploadSession":
        return cls(id=row.id, created_at=row.created_at, expires_at=row.expires_at)
