"""Import batch tables (B-40a): tenant-safe references, one item per import key, and states
that cannot contradict themselves."""

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.ids import uuid7
from payproof.domain.import_batch import import_key
from payproof.repositories.models import ImportBatch, ImportBatchItem
from tests.integration.factories import Tenant, add, add_fails

SHA = "0" * 64


def batch(t: Tenant, **over: object) -> ImportBatch:
    fields: dict[str, object] = {
        "company_id": t.company.id, "created_by": t.user.id, "customer_id": t.customer.id,
        "owner_id": t.user.id, "source": "UPLOAD",
    }  # fmt: skip
    return ImportBatch(id=uuid7(), **(fields | over))


def item(b: ImportBatch, name: str = "inv.pdf", **over: object) -> ImportBatchItem:
    fields: dict[str, object] = {
        "company_id": b.company_id, "batch_id": b.id, "position": 0, "file_name": name,
        "import_key": import_key(name, SHA), "size_bytes": 10, "sha256": SHA,
        "status": "QUEUED", "storage_key": f"import/{name}",
    }  # fmt: skip
    return ImportBatchItem(**(fields | over))


async def test_a_batch_belongs_to_one_company_with_its_customer_and_people(
    db: AsyncSession, a: Tenant, b: Tenant
) -> None:
    await add_fails(db, batch(a, customer_id=b.customer.id))
    await add_fails(db, batch(a, owner_id=b.user.id))
    await add_fails(db, batch(a, created_by=b.user.id))
    await add_fails(db, batch(a, source="SESSION"))  # a session batch names its session
    mine = batch(a)
    await add(db, mine)
    await add_fails(db, item(mine, company_id=b.company.id))  # another company's batch


async def test_the_same_file_under_the_same_name_is_one_item(db: AsyncSession, a: Tenant) -> None:
    mine = batch(a)
    await add(db, mine, item(mine))
    await add_fails(db, item(mine, position=1))
    await add(db, item(mine, "inv-copy.pdf", position=1))


async def test_states_need_their_reason_package_and_object(db: AsyncSession, a: Tenant) -> None:
    mine = batch(a)
    await add(db, mine)
    await add_fails(db, item(mine, status="FAILED"))  # no reason
    await add_fails(db, item(mine, status="READY"))  # no package
    await add_fails(db, item(mine, storage_key=None))  # open, nothing stored to process
    await add_fails(db, item(mine, status="PAID"))
    await add_fails(db, item(mine, status="FAILED", reason="NOT_A_REASON"))
    await add(db, item(mine, status="FAILED", reason="PATH_TRAVERSAL", storage_key=None))
