"""Internal comments over HTTP (B-42): who may write, one mention one notification with a deep
link, delivery re-checked at read time, nothing across companies, never in an export."""

import io
import logging
import uuid
import zipfile
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.repositories.models import DocumentVersion, ExportRecord, Membership
from payproof.seed.files import store_placeholders
from payproof.seed.fixtures import uid
from payproof.seed.identity import COMPANY_ID
from payproof.seed.packages import version_id
from payproof.services.export import zip_key
from payproof.storage.s3 import get_storage
from tests.api.test_contract import assert_matches
from tests.integration.factories import add, make_tenant, package

Auth = Callable[[str], dict[str, str]]
PKG = uid("pkg_1035")  # APPROVED_READY
MARKER = "Daxili qeyd: müştəri ilə danışıldı 5521"


async def _post(
    client: httpx.AsyncClient, auth: Auth, user: str = "u1", **over: Any
) -> httpx.Response:
    body = {"body": MARKER, "target": {"type": "PACKAGE"}, **over}
    return await client.post(f"/v1/packages/{PKG}/comments", headers=auth(user), json=body)


async def _bell(client: httpx.AsyncClient, auth: Auth, user: str) -> dict[str, Any]:
    r = await client.get("/v1/notifications", headers=auth(user))
    assert r.status_code == 200, r.text
    body: dict[str, Any] = r.json()
    body["mentions"] = [n for n in body["items"] if n.get("kind") == "MENTION"]
    return body


async def test_write_read_and_one_notification_per_mention(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    detail = (await client.get(f"/v1/packages/{PKG}", headers=auth("u2"))).json()
    before = await _bell(client, auth, "u2")
    assert (await _post(client, auth, "u5")).status_code == 403  # the auditor only reads
    r = await _post(client, auth, mention_user_ids=[str(uid("u2"))])
    assert r.status_code == 201, r.text
    c = r.json()
    assert_matches("Comment", c)
    assert [m["id"] for m in c["mentions"]] == [str(uid("u2"))]
    for body in ("Düzəliş", "Düzəliş 2"):  # re-mentioning the same person adds nothing
        r = await client.patch(
            f"/v1/comments/{c['id']}", headers=auth("u1"),
            json={"body": body, "mention_user_ids": [str(uid("u2"))]},
        )  # fmt: skip
        assert r.status_code == 200, r.text
    after = await _bell(client, auth, "u2")
    assert after["unread_count"] == before["unread_count"] + 1
    [n] = after["mentions"]
    assert_matches("Notification", n)
    assert MARKER not in n["text"]
    assert n["link"] == {
        "package_id": str(PKG), "package_version": detail["version"], "comment_id": c["id"],
        "anchor": f"comment-{c['id']}",
        "target": {"type": "PACKAGE", "rule_id": None, "field_path": None, "task_id": None},
    }  # fmt: skip
    listed = (await client.get(f"/v1/packages/{PKG}/comments", headers=auth("u5"))).json()
    assert_matches("CommentList", listed)
    assert [x["body"] for x in listed["items"]] == ["Düzəliş 2"]
    again = (await client.get(f"/v1/packages/{PKG}", headers=auth("u2"))).json()
    assert (again["version"], again["status"]) == (detail["version"], detail["status"])
    r = await client.patch(f"/v1/comments/{c['id']}", headers=auth("u2"), json={"body": "x"})
    assert r.status_code == 403  # only the author edits
    assert MARKER not in caplog.text and "Düzəliş" not in caplog.text  # no comment text in logs


async def test_delivery_is_rechecked_and_hidden_text_stays_hidden(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    c = (await _post(client, auth, mention_user_ids=[str(uid("u5")), str(uid("u2"))])).json()
    assert len((await _bell(client, auth, "u5"))["mentions"]) == 1
    count = (await _bell(client, auth, "u5"))["unread_count"]
    r = await client.post(
        f"/v1/comments/{c['id']}/hide", headers=auth("u5"), json={"reason": "Lazım deyil"}
    )
    assert r.status_code == 403  # the auditor never hides
    r = await client.post(
        f"/v1/comments/{c['id']}/hide", headers=auth("u2"), json={"reason": "Səhv paket"}
    )
    assert r.status_code == 200 and r.json()["body"] == MARKER  # the moderator still reads
    bell = await _bell(client, auth, "u5")
    assert (bell["mentions"], bell["unread_count"]) == ([], count - 1)  # not delivered any more
    [seen] = (await client.get(f"/v1/packages/{PKG}/comments", headers=auth("u5"))).json()["items"]
    assert (seen["body"], seen["mentions"], seen["hidden_reason"]) == (None, [], None)
    assert seen["hidden_at"] is not None
    r = await client.patch(f"/v1/comments/{c['id']}", headers=auth("u1"), json={"body": "y"})
    assert (r.status_code, r.json()["error"]["details"]["reason"]) == (422, "COMMENT_HIDDEN")

    c2 = (await _post(client, auth, mention_user_ids=[str(uid("u5"))])).json()
    bind_tenant(seeded, COMPANY_ID)
    m = (await seeded.scalars(select(Membership).where(Membership.user_id == uid("u5")))).one()
    m.active = False  # access lost after the mention
    await seeded.flush()
    assert (await client.get("/v1/notifications", headers=auth("u5"))).status_code == 401
    r = await client.get(f"/v1/packages/{PKG}/comments", headers=auth("u5"))
    assert r.status_code == 401 and c2["id"] not in r.text


async def test_mentions_and_candidates_stay_in_the_company(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    other = await make_tenant(seeded)
    foreign = package(other, "INV-F9")
    await add(seeded, foreign)
    answers = set()
    for who in (other.user.id, uid("u3"), uuid.uuid4()):  # foreign, assignee, nobody
        r = await _post(client, auth, mention_user_ids=[str(who)])
        assert r.status_code == 422, r.text
        answers.add(r.text)
    assert len(answers) == 1 and "MENTION_NOT_ALLOWED" in answers.pop()
    r = await client.get(f"/v1/packages/{PKG}/mention-candidates", headers=auth("u1"))
    assert_matches("UserRef", r.json()["items"][0])
    ids = {u["id"] for u in r.json()["items"]}
    assert str(uid("u5")) in ids and str(uid("u3")) not in ids and str(other.user.id) not in ids
    r = await client.get(f"/v1/packages/{PKG}/mention-candidates?q=zzz", headers=auth("u1"))
    assert r.json() == {"items": []}
    assert (
        await client.get(f"/v1/packages/{PKG}/mention-candidates", headers=auth("u5"))
    ).status_code == 403
    new = {"body": "x", "target": {"type": "PACKAGE"}}
    for method, path, body in [
        ("GET", f"/v1/packages/{foreign.id}/comments", None),
        ("POST", f"/v1/packages/{foreign.id}/comments", new),
        ("GET", f"/v1/packages/{foreign.id}/mention-candidates", None),
    ]:
        r = await client.request(method, path, headers=auth("u1"), json=body)
        assert r.status_code == 404, (path, r.text)


async def test_comment_text_never_reaches_the_export(
    client: httpx.AsyncClient, seeded: AsyncSession, auth: Auth
) -> None:
    bind_tenant(seeded, COMPANY_ID)
    await store_placeholders(get_storage(), (await seeded.scalars(select(DocumentVersion))).all())
    assert (await _post(client, auth, mention_user_ids=[str(uid("u2"))])).status_code == 201
    detail = (await client.get(f"/v1/packages/{PKG}", headers=auth("u1"))).json()
    r = await client.post(
        f"/v1/packages/{PKG}/export",
        headers={**auth("u1"), "Idempotency-Key": str(uuid.uuid4())},
        json={
            "expected_version": detail["version"],
            "expected_requirement_set_version": detail["requirement_set"]["version"],
            "document_version_ids": [str(version_id("pkg_1035", "invoice", 1))],
        },
    )  # the comment did not move the version: the approved v is still exportable
    assert r.status_code == 200, r.text
    rec = await seeded.scalar(
        select(ExportRecord).where(ExportRecord.id == r.json()["export"]["id"])
    )
    assert rec is not None
    z = zipfile.ZipFile(io.BytesIO(await get_storage().get(zip_key(rec.manifest_key))))
    assert "manifest.json" in z.namelist()
    for name in z.namelist():  # documents and manifest: no comment text, no comment at all
        assert MARKER.encode() not in z.read(name) and b"comment" not in z.read("manifest.json")
    report = await client.get(f"/v1/packages/{PKG}/internal-report", headers=auth("u5"))
    assert report.status_code == 200 and MARKER not in report.text
