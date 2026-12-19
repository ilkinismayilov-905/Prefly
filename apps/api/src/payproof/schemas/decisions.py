"""HTTP shape of the decision journal (openapi: PackageDecision, B-38a)."""

import datetime as dt
import uuid

from pydantic import BaseModel, ConfigDict, Field

from payproof.domain.decisions import DecisionKind
from payproof.schemas.auth import UserRef


class PackageDecision(BaseModel):
    id: uuid.UUID
    kind: DecisionKind
    package_version: int
    requirement_set_version: int | None  # null only for RESUBMIT without a rule set
    actor: UserRef
    reason: str | None
    required_work: str | None
    responsible: UserRef | None
    due_date: dt.date | None
    approval_id: uuid.UUID | None
    created_at: dt.datetime


class DecisionList(BaseModel):
    items: list[PackageDecision]  # oldest first


class _Bound(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_version: int = Field(ge=1)
    expected_requirement_set_version: int = Field(ge=1)


class ReturnForRevision(_Bound):
    reason: str = Field(max_length=2000)
    responsible_user_id: uuid.UUID
    required_work: str = Field(max_length=2000)
    due_date: dt.date


class Reject(_Bound):
    reason: str = Field(max_length=2000)


class Resubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_version: int = Field(ge=1)
