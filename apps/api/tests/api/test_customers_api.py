import datetime as dt
from collections.abc import Callable
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.auth import issue_dev_token
from payproof.core.settings import get_settings
from payproof.repositories.base import bind_tenant
from payproof.repositories.models import (
    AuditEvent,
    ContractReviewItem,
    CustomerContract,
    InvoicePackage,
    Membership,
    User,
)
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from tests.api.test_contract import assert_matches
from tests.integration.factories import make_tenant

Auth = Callable[[str], dict[str, str]]
C2 = f"/v1/customers/{uid('c2')}/requirements"


def _body(**over: Any) -> dict[str, Any]:
    return {
        "require_po": True,
        "require_delivery": True,
        "require_signature": True,
        "tolerance": "0.01",
        "effective_from": "2026-12-01",
        "reason": "Müştəri dekabrdan imzalı təhvil aktı tələb edir.",
        "expected_version": 1,
        **over,
    }


async def test_customers_and_rule_sets(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    r = await client.get("/v1/customers", headers=auth("u5"))
    assert r.status_code == 200
    for c in r.json()["items"]:
        assert_matches("Customer", c)
    assert (await client.post(C2, headers=auth("u1"), json=_body())).status_code == 403
    created = await client.post(C2, headers=auth("u2"), json=_body())
    assert created.status_code == 201, created.text
    assert_matches("RequirementSet", created.json())
    assert created.json()["version"] == 2
    history = (await client.get(C2, headers=auth("u5"))).json()["items"]
    assert [s["version"] for s in history] == [2, 1]
    detail = (await client.get(f"/v1/packages/{uid('pkg_1035')}", headers=auth("u2"))).json()
    assert (detail["status"], detail["version"]) == ("NEEDS_REVIEW", 2)


async def test_rule_set_validation(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    same = await client.post(C2, headers=auth("u2"), json=_body(require_signature=False))
    assert same.status_code == 422  # nothing changed
    assert (
        await client.post(C2, headers=auth("u2"), json=_body(tolerance="1.50"))
    ).status_code == 400
    assert (await client.post(C2, headers=auth("u2"), json=_body(reason="qısa"))).status_code == 400
    assert (
        await client.post(C2, headers=auth("u2"), json=_body(expected_version=3))
    ).status_code == 409


# --- customer profile (B-34a) ---

C1 = f"/v1/customers/{uid('c1')}"
C1_VOEN = "1402375611"  # fixtures/customers.json c1


def _new(**over: Any) -> dict[str, Any]:
    return {"name": "D Otel", "voen": "1500000001", "external_id": "DOT-1", **over}


async def _audit(db: AsyncSession, action: str) -> int:
    bind_tenant(db, COMPANY_ID)  # the test session reads as the demo company
    return await db.scalar(select(func.count()).where(AuditEvent.action == action)) or 0


async def test_create_customer_profile(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    body = _new(
        contact_name="Aysel Məmmədova", contact_phone="+994 50 000 00 00",
        finance_email="maliyye@d-otel.test", payment_term_days=30,
    )  # fmt: skip
    r = await client.post("/v1/customers", headers=auth("u1"), json=body)
    assert r.status_code == 201, r.text
    out = r.json()
    assert {k: out[k] for k in body} == body
    assert out["archived_at"] is None and out["current_requirements"] is None
    assert await _audit(seeded, "customer.created") == 1
    listed = (await client.get("/v1/customers?q=d otel", headers=auth("u5"))).json()["items"]
    assert [c["id"] for c in listed] == [out["id"]]


async def test_create_validation(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    for bad in (
        _new(voen="123"),
        _new(name=""),
        _new(payment_term_days=366),
        _new(finance_email="yox"),
        _new(extra="x"),  # extra=forbid
        {"voen": "1500000001"},  # name required
    ):
        r = await client.post("/v1/customers", headers=auth("u1"), json=bad)
        assert r.status_code == 400, (bad, r.text)
    # external_id is unique per company: a clash is a field error (422), not a VÖEN warning
    clash = await client.post("/v1/customers", headers=auth("u1"), json=_new(external_id="BMS-001"))
    assert clash.status_code == 422, clash.text
    assert clash.json()["error"]["details"]["fields"] == {"external_id": "artıq istifadə olunur"}


async def test_duplicate_voen_needs_confirmation(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    r = await client.post("/v1/customers", headers=auth("u1"), json=_new(voen=C1_VOEN))
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "DUPLICATE_VOEN"
    assert err["details"]["existing"] == [{"id": str(uid("c1")), "name": "B Mağazalar Şəbəkəsi"}]
    assert await _audit(seeded, "customer.created") == 0
    ok = await client.post(
        "/v1/customers", headers=auth("u1"), json=_new(voen=C1_VOEN, confirm_duplicate_voen=True)
    )
    assert ok.status_code == 201, ok.text
    # archived customers still count as duplicates
    assert (await client.post(f"{C1}/archive", headers=auth("u1"))).status_code == 200
    again = await client.post(
        "/v1/customers", headers=auth("u1"), json=_new(voen=C1_VOEN, external_id="DOT-2")
    )
    assert again.status_code == 409
    assert len(again.json()["error"]["details"]["existing"]) == 2


async def test_update_records_changed_fields(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    r = await client.patch(
        C1, headers=auth("u2"), json={"payment_term_days": 45, "name": "B Mağazalar Şəbəkəsi"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["payment_term_days"] == 45
    assert r.json()["external_id"] == "BMS-001"  # not sent, not changed
    bind_tenant(seeded, COMPANY_ID)
    event = await seeded.scalar(select(AuditEvent).where(AuditEvent.action == "customer.updated"))
    assert event is not None and event.object_id == uid("c1") and event.package_id is None
    assert event.detail["changes"] == [
        {"field": "payment_term_days", "before": None, "after": "45"}
    ]
    assert (await client.patch(C1, headers=auth("u2"), json={"name": None})).status_code == 400
    dup = await client.patch(C1, headers=auth("u1"), json={"voen": "1305884421"})  # c2's VÖEN
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "DUPLICATE_VOEN"
    ok = await client.patch(
        C1, headers=auth("u1"), json={"voen": "1305884421", "confirm_duplicate_voen": True}
    )
    assert ok.status_code == 200 and ok.json()["voen"] == "1305884421"


async def test_archive_and_restore_are_idempotent(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    first = await client.post(f"{C1}/archive", headers=auth("u1"))
    assert first.status_code == 200 and first.json()["archived_at"] is not None
    second = await client.post(f"{C1}/archive", headers=auth("u1"))
    assert second.status_code == 200 and second.json()["archived_at"] == first.json()["archived_at"]
    assert await _audit(seeded, "customer.archived") == 1
    active = (await client.get("/v1/customers", headers=auth("u5"))).json()["items"]
    assert str(uid("c1")) not in {c["id"] for c in active}
    every = await client.get("/v1/customers?include_archived=true", headers=auth("u5"))
    assert str(uid("c1")) in {c["id"] for c in every.json()["items"]}
    # packages stay with the archived customer
    pkg = await client.get(f"/v1/packages/{uid('pkg_1035')}", headers=auth("u2"))
    assert pkg.status_code == 200
    # read-only while archived: profile and requirements
    locked = await client.patch(C1, headers=auth("u1"), json={"payment_term_days": 10})
    assert locked.status_code == 409 and locked.json()["error"]["code"] == "CUSTOMER_ARCHIVED"
    rules = await client.post(
        f"{C1}/requirements", headers=auth("u2"), json=_body(expected_version=2)
    )
    assert rules.status_code == 409 and rules.json()["error"]["code"] == "CUSTOMER_ARCHIVED"
    for _ in range(2):
        restored = await client.post(f"{C1}/restore", headers=auth("u1"))
        assert restored.status_code == 200 and restored.json()["archived_at"] is None
    assert await _audit(seeded, "customer.restored") == 1


async def test_history_newest_first(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    await client.patch(C1, headers=auth("u1"), json={"contact_name": "Nigar"})
    await client.post(f"{C1}/archive", headers=auth("u1"))
    r = await client.get(f"{C1}/history", headers=auth("u5"))
    assert r.status_code == 200
    items = r.json()["items"]
    for item in items:
        assert_matches("CustomerHistoryEvent", item)
    # the test runs in one transaction (one now()), so seeded rule sets share the timestamp:
    # only the order of this test's own events is asserted
    profile = [i for i in items if i["action"] != "requirements_approved"]
    assert [i["action"] for i in profile] == ["archived", "updated"]
    assert profile[1]["changes"] == [{"field": "contact_name", "before": None, "after": "Nigar"}]
    assert profile[0]["actor"]["id"] == str(uid("u1"))
    rules = [i["changes"] for i in items if i["action"] == "requirements_approved"]
    assert len(rules) == 2  # c1 v1 + v2
    v2 = next(r for r in rules if r[0]["before"] is not None)  # v1 has no predecessor
    assert v2[0] == {"field": "require_signature", "before": "false", "after": "true"}


async def test_preview_matches_the_real_change_and_saves_nothing(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    proposed = {k: v for k, v in _body(require_po=False, expected_version=2).items()}
    preview_body = {k: v for k, v in proposed.items() if k not in ("reason", "expected_version")}
    bind_tenant(seeded, COMPANY_ID)
    events_before = await seeded.scalar(select(func.count()).select_from(AuditEvent))
    invalidated_before = await _audit(seeded, "approval.invalidated")
    versions_before = dict(
        (await seeded.execute(select(InvoicePackage.id, InvoicePackage.version))).all()
    )
    r = await client.post(f"{C1}/requirements/preview", headers=auth("u2"), json=preview_body)
    assert r.status_code == 200, r.text
    preview = r.json()
    assert_matches("RequirementPreview", preview)
    assert {"field": "require_po", "before": "true", "after": "false"} in preview["changes"]
    assert await seeded.scalar(select(func.count()).select_from(AuditEvent)) == events_before
    assert (
        await client.post(f"{C1}/requirements/preview", headers=auth("u1"), json=preview_body)
    ).status_code == 403
    created = await client.post(f"{C1}/requirements", headers=auth("u2"), json=proposed)
    assert created.status_code == 201, created.text
    seeded.expire_all()
    versions_after = dict(
        (await seeded.execute(select(InvoicePackage.id, InvoicePackage.version))).all()
    )
    bumped = sum(1 for k, v in versions_after.items() if v != versions_before[k])
    assert preview["affected_packages"] == bumped > 0
    invalidated = await _audit(seeded, "approval.invalidated") - invalidated_before
    assert preview["approvals_invalidated"] == invalidated


async def test_profile_writes_need_manage_customers(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    assert (await client.post("/v1/customers", headers=auth("u5"), json=_new())).status_code == 403
    assert (await client.patch(C1, headers=auth("u5"), json={"name": "X"})).status_code == 403
    assert (await client.post(f"{C1}/archive", headers=auth("u5"))).status_code == 403
    assert (await client.post(f"{C1}/archive", headers=auth("u3"))).status_code == 401


async def test_other_company_customer_is_not_found(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    t = await make_tenant(seeded)
    other = f"/v1/customers/{t.customer.id}"
    assert (await client.patch(other, headers=auth("u1"), json={"name": "X"})).status_code == 404
    assert (await client.post(f"{other}/archive", headers=auth("u1"))).status_code == 404
    assert (await client.post(f"{other}/restore", headers=auth("u1"))).status_code == 404
    assert (await client.get(f"{other}/history", headers=auth("u1"))).status_code == 404
    preview = _body()
    del preview["reason"], preview["expected_version"]
    assert (
        await client.post(f"{other}/requirements/preview", headers=auth("u2"), json=preview)
    ).status_code == 404
    listed = await client.get("/v1/customers?include_archived=true", headers=auth("u1"))
    assert str(t.customer.id) not in {c["id"] for c in listed.json()["items"]}
    # same VÖEN in another company is not a duplicate here
    own = await client.post("/v1/customers", headers=auth("u1"), json=_new(voen="1305884421"))
    assert own.status_code == 409  # c2 of this company only
    assert own.json()["error"]["details"]["existing"] == [
        {"id": str(uid("c2")), "name": "C Restoran Qrupu"}
    ]
    bind_tenant(seeded, t.company.id)
    await seeded.refresh(t.customer)
    assert t.customer.name != "X" and t.customer.archived_at is None


async def test_external_id_is_generated_when_omitted(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    body = _new()
    body.pop("external_id", None)
    r = await client.post("/v1/customers", headers=auth("u1"), json=body)
    assert r.status_code == 201, r.text
    assert r.json()["external_id"].startswith("MAN-")


# --- B-34b: price tolerance, field validation, permissions ---


def _preview(body: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in body.items() if k not in ("reason", "expected_version")}


async def test_price_tolerance_round_trip_and_omitted_when_absent(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    before = (await client.get(C2, headers=auth("u5"))).json()["items"][0]
    assert "price_tolerance" not in before  # omitted, not null: v1 has none
    assert_matches("RequirementSet", before)
    body = _body(require_signature=False, price_tolerance="0.05")
    preview = await client.post(f"{C2}/preview", headers=auth("u2"), json=_preview(body))
    assert preview.status_code == 200, preview.text
    assert {"field": "price_tolerance", "before": None, "after": "0.05"} in preview.json()[
        "changes"
    ]
    created = await client.post(C2, headers=auth("u2"), json=body)
    assert created.status_code == 201, created.text
    assert_matches("RequirementSet", created.json())
    assert created.json()["price_tolerance"] == "0.05"
    detail = (await client.get(f"/v1/packages/{uid('pkg_1035')}", headers=auth("u2"))).json()
    assert detail["requirement_set"]["price_tolerance"] == "0.05"
    customer = (await client.get("/v1/customers", headers=auth("u5"))).json()["items"]
    [c2] = [c for c in customer if c["id"] == str(uid("c2"))]
    assert c2["current_requirements"]["price_tolerance"] == "0.05"


async def test_semantic_errors_are_422_with_the_field(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    early = _body(effective_from="2026-08-14")  # c2 v1 is in force from 2026-08-15
    for url, body in ((C2, early), (f"{C2}/preview", _preview(early))):
        r = await client.post(url, headers=auth("u2"), json=body)
        assert r.status_code == 422, r.text
        assert list(r.json()["error"]["details"]["fields"]) == ["effective_from"]
    blank = await client.post(C2, headers=auth("u2"), json=_body(reason=" " * 12))
    assert blank.status_code == 422
    assert list(blank.json()["error"]["details"]["fields"]) == ["reason"]
    # out-of-format tolerances are refused by the schema (400) before any rule
    bad = await client.post(C2, headers=auth("u2"), json=_body(price_tolerance="1.50"))
    assert bad.status_code == 400
    assert bad.json()["error"]["details"]["fields"][0]["loc"][-1] == "price_tolerance"


async def test_requirements_writes_need_manage_requirements(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    user = User(email="admin-b34b@payproof.test", full_name="Admin", title="Admin")
    seeded.add(user)
    await seeded.flush()
    seeded.add(Membership(user_id=user.id, company_id=COMPANY_ID, role="admin"))
    await seeded.flush()
    token, _ = issue_dev_token(user.id, get_settings().jwt_secret.get_secret_value())
    admin = {"Authorization": f"Bearer {token}"}
    body = _body(require_signature=False, price_tolerance="0.02")
    for who in ("u1", "u5"):  # operator, readonly
        assert (await client.post(C2, headers=auth(who), json=body)).status_code == 403
        preview = await client.post(f"{C2}/preview", headers=auth(who), json=_preview(body))
        assert preview.status_code == 403
    assert (
        await client.post(f"{C2}/preview", headers=admin, json=_preview(body))
    ).status_code == 200
    created = await client.post(C2, headers=admin, json=body)
    assert created.status_code == 201, created.text
    retry = await client.post(C2, headers=admin, json=body)  # same expected_version
    assert retry.status_code == 409 and retry.json()["error"]["code"] == "VERSION_CONFLICT"
    versions = (await client.get(C2, headers=auth("u5"))).json()["items"]
    assert [s["version"] for s in versions] == [2, 1]


async def test_other_company_cannot_create_rules_here(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    t = await make_tenant(seeded)
    other = f"/v1/customers/{t.customer.id}/requirements"
    r = await client.post(other, headers=auth("u2"), json=_body(price_tolerance="0.05"))
    assert r.status_code == 404
    bind_tenant(seeded, t.company.id)
    assert await seeded.scalar(select(func.count()).select_from(AuditEvent)) == 0


async def test_contract_versions_list_matches_contract(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    bind_tenant(seeded, COMPANY_ID)
    seeded.add(
        CustomerContract(
            customer_id=uid("c2"),
            company_id=COMPANY_ID,
            version=1,
            status="ACTIVE",
            effective_from=dt.date(2026, 1, 1),
            sha256="a" * 64,
            filename="contract.pdf",
            content_type="application/pdf",
            uploaded_by=uid("u2"),
        )
    )
    await seeded.flush()
    r = await client.get(f"/v1/customers/{uid('c2')}/contracts", headers=auth("u5"))
    assert r.status_code == 200
    [item] = r.json()["items"]
    assert_matches("ContractVersion", item)
    assert item["version"] == 1 and "effective_to" not in item
    missing = await client.get(f"/v1/customers/{uid('nope')}/contracts", headers=auth("u5"))
    assert missing.status_code == 404


async def test_contract_reviews_list_open_items(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    bind_tenant(seeded, COMPANY_ID)
    contract = CustomerContract(
        customer_id=uid("c2"),
        company_id=COMPANY_ID,
        version=1,
        status="ACTIVE",
        effective_from=dt.date(2026, 1, 1),
        sha256="b" * 64,
        filename="contract.pdf",
        content_type="application/pdf",
        uploaded_by=uid("u2"),
    )
    seeded.add(contract)
    await seeded.flush()
    seeded.add(
        ContractReviewItem(
            customer_id=uid("c2"),
            company_id=COMPANY_ID,
            contract_id=contract.id,
            reason="CONFLICT",
            kind="PRICE",
            value="1000.00, 1200.00",
            status="OPEN",
        )
    )
    await seeded.flush()
    r = await client.get(f"/v1/customers/{uid('c2')}/contract-reviews", headers=auth("u5"))
    assert r.status_code == 200
    [item] = r.json()["items"]
    assert_matches("ContractReviewItem", item)
    assert item["reason"] == "CONFLICT" and item["kind"] == "PRICE"
