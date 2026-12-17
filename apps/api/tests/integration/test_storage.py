import datetime as dt
import uuid
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx

from payproof.core.settings import get_settings
from payproof.storage.s3 import LINK_TTL, Storage, get_storage


async def test_put_get_and_signed_link() -> None:
    storage = get_storage()
    key = f"test/{uuid.uuid4()}/Faktura-ə.pdf"
    await storage.put(key, b"%PDF-1.4 demo", "application/pdf")
    assert await storage.get(key) == b"%PDF-1.4 demo"
    url, expires = storage.signed_url(key, "Faktura-ə.pdf")
    async with httpx.AsyncClient() as c:
        r = await c.get(url)
        assert r.status_code == 200 and r.content == b"%PDF-1.4 demo"
        assert "filename*=UTF-8''Faktura-%C9%99.pdf" in r.headers["content-disposition"]
        tampered = url.replace("X-Amz-Signature=", "X-Amz-Signature=0")
        assert (await c.get(tampered)).status_code == 403  # private: only the signed link works
        assert (await c.get(url.split("?")[0])).status_code == 403
    assert 290 <= (expires - expires.now(expires.tzinfo)).total_seconds() <= 300


def test_links_are_signed_for_the_public_address() -> None:
    s = get_settings()
    storage = Storage(
        "http://minio:9000", s.s3_access_key, s.s3_secret_key.get_secret_value(), s.s3_bucket,
        public_endpoint="http://localhost:9000",
    )  # fmt: skip
    url, _ = storage.signed_url("k/a.pdf", "a.pdf")
    assert url.startswith("http://localhost:9000/")  # never the in-network name


class _RecordingS3:
    """Stands in for the boto3 client: records the parameters of every call."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def put_object(self, **kw: Any) -> None:
        self.calls.append(("put_object", kw))

    def delete_object(self, **kw: Any) -> None:
        self.calls.append(("delete_object", kw))


def _storage() -> tuple[Storage, _RecordingS3]:
    s = get_settings()
    storage = Storage(
        "http://localhost:9000", s.s3_access_key, s.s3_secret_key.get_secret_value(), "bucket"
    )
    fake = _RecordingS3()
    storage._s3 = fake  # type: ignore[assignment]
    return storage, fake


async def test_objects_are_written_private_and_can_be_deleted() -> None:
    storage, s3 = _storage()
    await storage.put("c/p/v", b"%PDF", "application/pdf")
    await storage.delete("c/p/v")
    [(put, params), (delete, gone)] = s3.calls
    assert put == "put_object" and params["ContentType"] == "application/pdf"
    assert not {"ACL", "GrantRead", "GrantFullControl"} & params.keys()  # bucket default: private
    assert (delete, gone) == ("delete_object", {"Bucket": "bucket", "Key": "c/p/v"})


def test_signed_link_is_short_lived_and_read_only() -> None:
    storage, _ = _storage()
    before = dt.datetime.now(dt.UTC)
    url, expires = storage.signed_url("c/p/v", "a.pdf")
    query = parse_qs(urlsplit(url).query)
    assert LINK_TTL.total_seconds() <= 300
    assert query["X-Amz-Expires"] == [str(int(LINK_TTL.total_seconds()))]
    assert before + LINK_TTL <= expires <= dt.datetime.now(dt.UTC) + LINK_TTL
    assert "X-Amz-Signature" in query and "x-amz-acl" not in url.lower()
