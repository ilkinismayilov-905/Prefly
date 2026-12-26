"""Every /v1 route declares its permission, and every role gets exactly what
domain/permissions.py grants it — over HTTP, not only in the matrix (B-31a)."""

import inspect
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.api.deps import current_member
from payproof.core.auth import issue_dev_token
from payproof.core.settings import get_settings
from payproof.domain.enums import Role
from payproof.domain.permissions import Permission, can
from payproof.main import create_app
from payproof.repositories.models import Membership, User
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from tests.integration.factories import add

P = Permission
MEMBER = "member"  # any signed-in member; the handler scopes to the caller (own notifications…)
PUBLIC = {("GET", "/v1/health"), ("GET", "/v1/auth/dev-users"), ("POST", "/v1/auth/dev-login")}
EXPECTED: dict[tuple[str, str], Permission | str] = {
    ("GET", "/v1/me"): MEMBER,
    ("POST", "/v1/demo/reset"): MEMBER,  # dev only (test_auth_api)
    ("GET", "/v1/notifications"): MEMBER,
    ("POST", "/v1/notifications/{notification_id}/read"): MEMBER,
    ("POST", "/v1/notifications/read-all"): MEMBER,
    ("GET", "/v1/users"): P.VIEW,
    ("GET", "/v1/company/policy"): P.VIEW,
    ("PATCH", "/v1/company/policy"): P.MANAGE_COMPANY_POLICY,
    ("GET", "/v1/dashboard"): P.VIEW,
    ("GET", "/v1/packages"): P.VIEW,
    ("GET", "/v1/packages/{package_id}"): P.VIEW,
    ("GET", "/v1/packages/{package_id}/audit"): P.VIEW,
    ("GET", "/v1/audit"): P.VIEW,
    ("GET", "/v1/documents/versions/{version_id}/file"): P.VIEW,
    ("GET", "/v1/jobs/{job_id}"): P.VIEW,
    ("GET", "/v1/packages/{package_id}/match-candidates"): P.VIEW,
    ("GET", "/v1/packages/{package_id}/allocations"): P.VIEW,
    ("GET", "/v1/packages/{package_id}/duplicates"): P.VIEW,
    ("POST", "/v1/packages/{package_id}/duplicates/dismiss"): P.EDIT_PACKAGE,
    ("GET", "/v1/tasks"): P.VIEW,
    ("GET", "/v1/exports/{export_id}/download"): P.VIEW,
    ("GET", "/v1/packages/{package_id}/internal-report"): P.VIEW,
    ("GET", "/v1/customers"): P.VIEW,
    ("GET", "/v1/customers/{customer_id}/contracts"): P.VIEW,
    ("GET", "/v1/customers/{customer_id}/contract-reviews"): P.VIEW,
    ("GET", "/v1/customers/{customer_id}/requirements"): P.VIEW,
    ("GET", "/v1/events"): P.VIEW,
    ("POST", "/v1/packages"): P.EDIT_PACKAGE,
    ("POST", "/v1/packages/{package_id}/documents"): P.EDIT_PACKAGE,
    ("POST", "/v1/documents/{document_id}/versions"): P.EDIT_PACKAGE,
    # Smart Upload intake (B-39a): package editors only, never the read-only auditor
    ("POST", "/v1/upload-sessions"): P.EDIT_PACKAGE,
    ("GET", "/v1/upload-sessions/{session_id}/files"): P.EDIT_PACKAGE,
    ("POST", "/v1/upload-sessions/{session_id}/files"): P.EDIT_PACKAGE,
    ("DELETE", "/v1/upload-sessions/{session_id}/files/{file_id}"): P.EDIT_PACKAGE,
    # B-39b classification and grouping: the same editors; the auditor only reads packages
    ("POST", "/v1/upload-sessions/{session_id}/classify"): P.EDIT_PACKAGE,
    ("GET", "/v1/upload-sessions/{session_id}/proposal"): P.EDIT_PACKAGE,
    ("PUT", "/v1/upload-sessions/{session_id}/files/{file_id}/kind"): P.EDIT_PACKAGE,
    ("POST", "/v1/upload-sessions/{session_id}/groups"): P.EDIT_PACKAGE,
    # B-40a bulk import: the same editors; it creates packages, never approves or exports
    ("POST", "/v1/import-batches"): P.EDIT_PACKAGE,
    ("POST", "/v1/upload-sessions/{session_id}/import-batches"): P.EDIT_PACKAGE,
    ("GET", "/v1/import-batches"): P.EDIT_PACKAGE,
    ("GET", "/v1/import-batches/{batch_id}"): P.EDIT_PACKAGE,
    # B-40b recovery: the same editors (the auditor sees no import, as in B-40a)
    ("POST", "/v1/import-batches/{batch_id}/retry-failed"): P.EDIT_PACKAGE,
    ("POST", "/v1/import-batches/{batch_id}/cancel-unstarted"): P.EDIT_PACKAGE,
    ("GET", "/v1/import-batches/{batch_id}/error-report"): P.EDIT_PACKAGE,
    ("POST", "/v1/packages/{package_id}/matches"): P.EDIT_PACKAGE,
    ("POST", "/v1/packages/{package_id}/validate"): P.EDIT_PACKAGE,
    ("POST", "/v1/packages/{package_id}/signature-review"): P.EDIT_PACKAGE,
    ("PATCH", "/v1/fields/{field_id}"): P.EDIT_PACKAGE,
    ("POST", "/v1/packages/{package_id}/tasks"): P.MANAGE_TASKS,
    ("PATCH", "/v1/tasks/{task_id}"): P.MANAGE_TASKS,
    ("DELETE", "/v1/tasks/{task_id}"): P.MANAGE_TASKS,
    ("POST", "/v1/customers/{customer_id}/contracts"): P.MANAGE_REQUIREMENTS,
    ("POST", "/v1/customers/{customer_id}/requirements"): P.MANAGE_REQUIREMENTS,
    ("POST", "/v1/customers/{customer_id}/requirements/preview"): P.MANAGE_REQUIREMENTS,
    ("POST", "/v1/contract-reviews/{review_id}/accept"): P.MANAGE_REQUIREMENTS,
    ("POST", "/v1/contract-reviews/{review_id}/dismiss"): P.MANAGE_REQUIREMENTS,
    ("POST", "/v1/contract-reviews/{review_id}/reopen"): P.MANAGE_REQUIREMENTS,
    ("GET", "/v1/customers/{customer_id}/history"): P.VIEW,
    ("POST", "/v1/customers"): P.MANAGE_CUSTOMERS,
    ("PATCH", "/v1/customers/{customer_id}"): P.MANAGE_CUSTOMERS,
    ("POST", "/v1/customers/{customer_id}/archive"): P.MANAGE_CUSTOMERS,
    ("POST", "/v1/customers/{customer_id}/restore"): P.MANAGE_CUSTOMERS,
    ("POST", "/v1/packages/{package_id}/approve"): P.APPROVE_PACKAGE,
    ("GET", "/v1/packages/{package_id}/decisions"): P.VIEW,
    ("POST", "/v1/packages/{package_id}/return-for-revision"): P.APPROVE_PACKAGE,
    ("POST", "/v1/packages/{package_id}/reject"): P.APPROVE_PACKAGE,
    ("POST", "/v1/packages/{package_id}/resubmit"): P.EDIT_PACKAGE,
    ("POST", "/v1/packages/{package_id}/export"): P.EXPORT_PACKAGE,
    ("DELETE", "/v1/packages/{package_id}"): P.DELETE_PACKAGE,
    # B-42 internal comments: everyone who views reads them; the auditor never writes or hides
    ("GET", "/v1/inbox/review"): P.EDIT_PACKAGE,  # mail review queue; operator-level (B-43b)
    ("POST", "/v1/inbox/messages/{message_id}/reprocess"): P.EDIT_PACKAGE,  # FAILED only
    ("GET", "/v1/packages/{package_id}/comments"): P.VIEW,
    ("POST", "/v1/packages/{package_id}/comments"): P.COMMENT,
    ("GET", "/v1/packages/{package_id}/mention-candidates"): P.COMMENT,
    ("PATCH", "/v1/comments/{comment_id}"): P.COMMENT,  # author only, in the service
    ("POST", "/v1/comments/{comment_id}/hide"): P.COMMENT,  # own, or MODERATE_COMMENTS
    ("GET", "/v1/receivables"): P.VIEW,
    ("GET", "/v1/packages/{package_id}/receivable"): P.VIEW,
    ("GET", "/v1/packages/{package_id}/receivable/reminder-preview"): P.MANAGE_RECEIVABLES,
    ("POST", "/v1/packages/{package_id}/receivable/payments"): P.MANAGE_RECEIVABLES,
    ("POST", "/v1/receivable-entries/{entry_id}/reverse"): P.MANAGE_RECEIVABLES,
}
NO_ALLOWED_CALL = {("GET", "/v1/events"), ("POST", "/v1/demo/reset")}  # a stream; a full reset


def _routes(app: FastAPI) -> Iterator[tuple[str, APIRoute]]:
    """(prefix, route); FastAPI 0.16x keeps included routers unflattened."""
    for r in app.routes:
        if isinstance(r, APIRoute):
            yield "", r
        elif (inner := getattr(r, "original_router", None)) is not None:
            yield from ((r.include_context.prefix, x) for x in inner.routes)  # type: ignore[attr-defined]


def _calls(d: Dependant) -> Iterator[Callable[..., Any]]:
    for sub in d.dependencies:
        if sub.call is not None:
            yield sub.call
        yield from _calls(sub)


def _declared(route: APIRoute) -> set[Permission | str]:
    found: set[Permission | str] = set()
    for call in _calls(route.dependant):
        if call is current_member:
            found.add(MEMBER)
        elif getattr(call, "__qualname__", "") == "require.<locals>.check":
            found.add(inspect.getclosurevars(call).nonlocals["permission"])
    return found


def _served() -> dict[tuple[str, str], set[Permission | str]]:
    app = create_app(get_settings().model_copy(update={"env": "dev"}))
    return {
        (m, prefix + r.path): _declared(r)
        for prefix, r in _routes(app)
        for m in r.methods or ()
        if m != "HEAD"
    }


def test_every_route_declares_its_permission() -> None:
    served = _served()
    assert set(served) == set(EXPECTED) | PUBLIC, "new route: add it to EXPECTED"
    for key, perm in EXPECTED.items():
        assert perm in served[key], key
        assert served[key] <= {MEMBER, perm}, key  # a permission check implies a member
    for key in PUBLIC:
        assert MEMBER not in served[key], key


@pytest.fixture
async def admin(seeded: AsyncSession) -> str:
    user = User(email="admin@payproof.test", full_name="Admin", title="Admin")
    await add(seeded, user)
    await add(seeded, Membership(user_id=user.id, company_id=COMPANY_ID, role="admin"))
    return str(user.id)


ROLES = {"u1": Role.OPERATOR, "u2": Role.APPROVER, "u5": Role.READONLY, "admin": Role.ADMIN}


@pytest.mark.parametrize("user", [*ROLES, "u3"])
async def test_http_answers_follow_the_matrix(
    client: httpx.AsyncClient, seeded: AsyncSession, admin: str, user: str
) -> None:
    user_id = uuid.UUID(admin) if user == "admin" else uid(user)
    token, _ = issue_dev_token(user_id, get_settings().jwt_secret.get_secret_value())
    headers = {"Authorization": f"Bearer {token}", "Idempotency-Key": str(uuid.uuid4())}
    for (method, path), perm in EXPECTED.items():
        url = path.format_map({k: uuid.uuid4() for k in _params(path)})
        if user == "u3":  # assignee (ADR-0008): cannot sign in at all
            expected_denied = 401
        elif perm == MEMBER or can(ROLES[user], Permission(perm)):
            if (method, path) in NO_ALLOWED_CALL:
                continue
            expected_denied = None
        else:
            expected_denied = 403
        r = await client.request(method, url, headers=headers)
        if expected_denied is None:
            assert r.status_code not in (401, 403), (user, method, path, r.text)
        else:
            assert r.status_code == expected_denied, (user, method, path, r.text)


def _params(path: str) -> list[str]:
    return [p.split("}")[0] for p in path.split("{")[1:]]
