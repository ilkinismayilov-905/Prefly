"""GET /v1/packages in SQL (I-46b follow-up): filter, sort and page in the database, then derive
the state of one page only. Takes over the filters and sorts that depend on columns alone; a
status, issue or text filter, or a sort by derived state, needs every package's state and stays
on the in-memory path (`package_list.page`). Both paths must return the same page — see
tests/integration/test_package_list_sql.py."""

from typing import Any

from sqlalchemy import ColumnElement, Select, and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnClause

from payproof.core.paging import decode_cursor, encode_cursor
from payproof.repositories.models import Customer, InvoicePackage, User
from payproof.schemas import packages as s
from payproof.services.package_list import ListQuery, list_item
from payproof.services.package_query import load_states

# Python compares text by code point and puts a missing value first; "C" collation and a
# coalesce give the same order in SQL, so a page does not change with the path taken.
_C = "C"
_SORT: dict[str, Any] = {
    "invoice_number": func.coalesce(InvoicePackage.invoice_number, "").collate(_C),
    "customer": Customer.name.collate(_C),
    "invoice_date": func.coalesce(InvoicePackage.invoice_date, func.date("0001-01-01")),
    "updated_at": InvoicePackage.updated_at,
    "owner": User.full_name.collate(_C),
}


def handles(f: ListQuery) -> bool:
    return not (f.statuses or f.issue or f.q) and f.sort.removeprefix("-") in _SORT


def _where(f: ListQuery) -> list[ColumnElement[bool]]:
    where: list[ColumnElement[bool]] = [InvoicePackage.deleted_at.is_(None)]
    if f.customer_id:
        where.append(InvoicePackage.customer_id == f.customer_id)
    if f.owner_id:
        where.append(InvoicePackage.owner_id == f.owner_id)
    if f.date_from:
        where.append(
            and_(
                InvoicePackage.invoice_date.is_not(None), InvoicePackage.invoice_date >= f.date_from
            )
        )
    if f.date_to:
        where.append(
            and_(InvoicePackage.invoice_date.is_not(None), InvoicePackage.invoice_date <= f.date_to)
        )
    return where


def _joined(q: Select[Any]) -> Select[Any]:
    return q.join(Customer, Customer.id == InvoicePackage.customer_id).join(
        User, User.id == InvoicePackage.owner_id
    )


async def list_page(session: AsyncSession, f: ListQuery) -> s.PackagePage:
    where = _where(f)
    total = await session.scalar(
        _joined(select(func.count()).select_from(InvoicePackage)).where(*where)
    )
    key: ColumnElement[Any] | ColumnClause[Any] = _SORT[f.sort.removeprefix("-")]
    key = key.desc() if f.sort.startswith("-") else key.asc()
    start = decode_cursor(f.cursor)
    ids = (
        await session.scalars(
            _joined(select(InvoicePackage.id))
            .where(*where)
            .order_by(key, InvoicePackage.id)  # ties by id, ascending, in both directions
            .offset(start)
            .limit(f.limit)
        )
    ).all()
    by_id = {st.package.id: st for st in await load_states(session, ids)} if ids else {}
    count = total or 0
    end = start + f.limit
    return s.PackagePage(
        items=[list_item(by_id[i]) for i in ids if i in by_id],
        next_cursor=encode_cursor(end) if end < count else None,
        total_count=count,
    )
