import uuid
from collections.abc import Sequence

from sqlalchemy import or_

from payproof.repositories.base import BaseRepository
from payproof.repositories.models import Customer, RequirementSet


def _like(q: str) -> str:
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class CustomerRepository(BaseRepository[Customer]):
    model = Customer

    async def search(self, q: str | None, *, include_archived: bool) -> Sequence[Customer]:
        """Case-insensitive match on name, VÖEN or external ID; archived ones only on request."""
        stmt = self._select().order_by(Customer.name)
        if not include_archived:
            stmt = stmt.where(Customer.archived_at.is_(None))
        if q and q.strip():
            pattern = _like(q.strip())
            stmt = stmt.where(
                or_(
                    Customer.name.ilike(pattern, escape="\\"),
                    Customer.voen.ilike(pattern, escape="\\"),
                    Customer.external_id.ilike(pattern, escape="\\"),
                )
            )
        return (await self.session.scalars(stmt)).all()

    async def locked(self, id_: uuid.UUID) -> Customer | None:
        """Row lock: profile writes, archive and new rule sets of one customer run one at a time."""
        stmt = self._select().where(Customer.id == id_).with_for_update()
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def with_voen(self, voen: str, *, other_than: uuid.UUID | None) -> Sequence[Customer]:
        """Customers of this company with the VÖEN — archived ones included."""
        stmt = self._select().where(Customer.voen == voen).order_by(Customer.name)
        if other_than is not None:
            stmt = stmt.where(Customer.id != other_than)
        return (await self.session.scalars(stmt)).all()

    async def external_id_taken(self, external_id: str, *, other_than: uuid.UUID | None) -> bool:
        stmt = self._select().where(Customer.external_id == external_id)
        if other_than is not None:
            stmt = stmt.where(Customer.id != other_than)
        return (await self.session.scalars(stmt.limit(1))).first() is not None


class RequirementSetRepository(BaseRepository[RequirementSet]):
    model = RequirementSet

    async def latest(self, customer_id: uuid.UUID) -> RequirementSet | None:
        """Current rules = highest version (ADR-0009)."""
        stmt = (
            self._select()
            .where(RequirementSet.customer_id == customer_id)
            .order_by(RequirementSet.version.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()
