import datetime as dt
import uuid

from sqlalchemy import BigInteger, CheckConstraint, Date, Identity, Index, Integer, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from payproof.domain.decisions import MIN_REASON, DecisionKind
from payproof.repositories.orm import Base, TenantEntity, member_fk, one_of, same_tenant_fk

_RETURN = "kind = 'RETURN_FOR_REVISION'"


class PackageDecision(TenantEntity, Base):
    """Append-only decision journal (B-38a, `domain.decisions`): a trigger rejects UPDATE and
    DELETE. Bound to the package version and the rule set the decider saw."""

    __tablename__ = "package_decisions"
    __table_args__ = (
        same_tenant_fk("package_id", "invoice_packages"),
        same_tenant_fk("requirement_set_id", "requirement_sets"),
        same_tenant_fk("approval_id", "approval_records"),
        member_fk("actor_id"),
        member_fk("responsible_id"),  # a member of the same company
        one_of("kind", DecisionKind, "kind_known"),
        CheckConstraint("package_version >= 1", name="package_version_positive"),
        CheckConstraint(
            "kind IN ('APPROVE', 'RESUBMIT')"
            f" OR length(trim(coalesce(reason, ''))) >= {MIN_REASON}",
            name="reason_present",
        ),
        CheckConstraint(
            f"({_RETURN}) = (responsible_id IS NOT NULL AND due_date IS NOT NULL"
            f" AND length(trim(coalesce(required_work, ''))) >= {MIN_REASON})",
            name="return_details",
        ),
        CheckConstraint("(kind = 'APPROVE') = (approval_id IS NOT NULL)", name="approval_link"),
        CheckConstraint("kind = 'RESUBMIT' OR requirement_set_id IS NOT NULL", name="rule_set"),
        # one effective decision per package version: two parallel deciders cannot both win
        Index(
            "uq_package_decisions_effective",
            "package_id",
            "package_version",
            unique=True,
            postgresql_where=text("kind <> 'RESUBMIT'"),
        ),
        Index("ix_package_decisions_package_id_seq", "package_id", "seq"),
    )

    # journal order: created_at is the transaction start, uuid7 is not monotonic within a ms
    seq: Mapped[int] = mapped_column(BigInteger, Identity(always=True), unique=True)
    package_id: Mapped[uuid.UUID] = mapped_column()
    package_version: Mapped[int] = mapped_column(Integer)
    requirement_set_id: Mapped[uuid.UUID | None] = mapped_column()
    kind: Mapped[str] = mapped_column(Text)
    actor_id: Mapped[uuid.UUID] = mapped_column()
    approval_id: Mapped[uuid.UUID | None] = mapped_column()
    reason: Mapped[str | None] = mapped_column(Text)
    required_work: Mapped[str | None] = mapped_column(Text)
    responsible_id: Mapped[uuid.UUID | None] = mapped_column()
    due_date: Mapped[dt.date | None] = mapped_column(Date)
