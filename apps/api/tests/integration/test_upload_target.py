"""S-37: an upload versions the first document of its type, a named one, or adds a new one."""

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.repositories.base import bind_tenant
from payproof.services.upload import NEW, _document
from tests.integration.factories import Tenant, make_matched_package


async def test_upload_targets_first_new_or_named_document(db: AsyncSession, a: Tenant) -> None:
    m = await make_matched_package(db, a)  # has one delivery document
    bind_tenant(db, a.company.id)
    first = await _document(db, m.package, "delivery", None)
    second = await _document(db, m.package, "delivery", NEW)
    assert second.id != first.id and second.type == "delivery"
    assert (await _document(db, m.package, "delivery", None)).id == first.id  # stays stable
    assert (await _document(db, m.package, "delivery", second.id)).id == second.id
