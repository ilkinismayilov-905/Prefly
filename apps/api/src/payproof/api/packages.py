"""Package list and dashboard (read-only); duplicate review and its dismissal (B-35b)."""

import datetime as dt
import uuid
from dataclasses import replace
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict

from payproof.api.deps import Member, Session, require
from payproof.core.errors import DomainError
from payproof.domain.duplicates import Reason
from payproof.domain.enums import PackageStatus
from payproof.domain.permissions import Permission
from payproof.schemas import packages as s
from payproof.schemas.auth import UserRef
from payproof.schemas.detail import PackageDetail
from payproof.schemas.metrics import Dashboard
from payproof.services import duplicates, package_list, package_list_sql
from payproof.services.dashboard import build_dashboard
from payproof.services.package_detail import package_detail
from payproof.services.package_query import load_states

router = APIRouter(tags=["packages"])
Viewer = Annotated[Member, Depends(require(Permission.VIEW))]
Editor = Annotated[Member, Depends(require(Permission.EDIT_PACKAGE))]
SORT_PATTERN = f"^-?({'|'.join(package_list.SORT_KEYS)})$"


def _statuses(raw: str | None) -> frozenset[PackageStatus]:
    """`status=NEEDS_FIX,NEEDS_REVIEW` (openapi: form, explode=false)."""
    try:
        return frozenset(PackageStatus(v) for v in (raw or "").split(",") if v)
    except ValueError:
        raise DomainError(details={"fields": [{"loc": ["query", "status"]}]}) from None


def _filters(
    status: str | None = None,
    customer_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
    issue: Annotated[str | None, Query(pattern=r"^R-0(0[1-9]|10)$")] = None,
    date_from: Annotated[dt.date | None, Query(alias="from")] = None,
    date_to: Annotated[dt.date | None, Query(alias="to")] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> package_list.ListQuery:
    """The list filters; the dashboard takes the same ones, so its counts match the list."""
    return package_list.ListQuery(
        statuses=_statuses(status),
        customer_id=customer_id,
        owner_id=owner_id,
        issue=issue,
        date_from=date_from,
        date_to=date_to,
        q=q,
    )


Filters = Annotated[package_list.ListQuery, Depends(_filters)]


@router.get("/dashboard", response_model=Dashboard, tags=["dashboard"])
async def get_dashboard(session: Session, _: Viewer, f: Filters) -> Dashboard:
    return await build_dashboard(session, now=dt.datetime.now(dt.UTC), query=f)


@router.get("/packages/{package_id}", response_model=PackageDetail)
async def get_package(package_id: uuid.UUID, session: Session, member: Viewer) -> PackageDetail:
    return await package_detail(session, package_id, viewer_role=member.role)


@router.get("/packages", response_model=s.PackagePage)
async def list_packages(
    session: Session,
    _: Viewer,
    f: Filters,
    sort: Annotated[str, Query(pattern=SORT_PATTERN)] = "-updated_at",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: str | None = None,
) -> s.PackagePage:
    query = replace(f, sort=sort, limit=limit, cursor=cursor)
    if package_list_sql.handles(query):
        return await package_list_sql.list_page(session, query)
    return package_list.page(await load_states(session), query)


# B-35b duplicate review (openapi DuplicateMatch / DuplicateReview)
class DuplicateMatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    package_id: uuid.UUID
    invoice_number: str | None
    status: PackageStatus
    version_no: int
    hard: bool
    reasons: list[Reason]


class Dismissal(BaseModel):
    reason: str
    by: UserRef
    at: dt.datetime


class DuplicateReview(BaseModel):
    matches: list[DuplicateMatch]
    dismissal: Dismissal | None


class DismissRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str  # 10..500 after trimming: checked by the service (422, as in the contract)


@router.get("/packages/{package_id}/duplicates", response_model=DuplicateReview)
async def get_duplicates(package_id: uuid.UUID, session: Session, _: Viewer) -> DuplicateReview:
    return DuplicateReview.model_validate(await duplicates.review(session, package_id))


@router.post("/packages/{package_id}/duplicates/dismiss", response_model=DuplicateReview)
async def dismiss_duplicates(
    package_id: uuid.UUID, body: DismissRequest, session: Session, member: Editor
) -> DuplicateReview:
    out = await duplicates.dismiss(
        session, actor_id=member.user_id, package_id=package_id, reason=body.reason
    )
    return DuplicateReview.model_validate(out)
