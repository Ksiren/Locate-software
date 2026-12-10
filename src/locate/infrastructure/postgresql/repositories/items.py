from sqlalchemy import column, select, table, text
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session, sessionmaker

from locate.application.public_item import PublicItem
from locate.domain.item import ItemStatus
from locate.domain.item_registration import ItemEdit, NewItem

_PUBLIC_FIELDS = ("id", "public_description", "found_place", "found_at", "status")
_ITEMS = table("items", *(column(name) for name in (*_PUBLIC_FIELDS, "hidden_features")))
_PUBLIC = _ITEMS.c[_PUBLIC_FIELDS]
_MATCH_DESCRIPTION = text(
    "strpos(lower(public_description COLLATE pg_catalog.pg_unicode_fast), "
    "lower(CAST(:query AS text) COLLATE pg_catalog.pg_unicode_fast)) > 0"
)


def _public_item(row: RowMapping) -> PublicItem:
    return PublicItem(
        id=row["id"],
        public_description=row["public_description"],
        found_place=row["found_place"],
        found_at=row["found_at"],
        status=ItemStatus(row["status"]),
    )


class PostgresItemRepository:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def search(self, query: str) -> list[PublicItem]:
        statement = select(*_PUBLIC).where(_MATCH_DESCRIPTION).order_by(_ITEMS.c.id)
        with self._sessions() as session:
            rows = session.execute(statement, {"query": query}).mappings()
            return [_public_item(row) for row in rows]

    def get(self, item_id: int) -> PublicItem | None:
        statement = select(*_PUBLIC).where(_ITEMS.c.id == item_id)
        with self._sessions() as session:
            row = session.execute(statement).mappings().one_or_none()
            return _public_item(row) if row is not None else None

    def add(self, item: NewItem) -> PublicItem:
        statement = _ITEMS.insert().values(**item).returning(*_PUBLIC)
        with self._sessions.begin() as session:
            return _public_item(session.execute(statement).mappings().one())

    def update(self, item_id: int, changes: ItemEdit) -> PublicItem | None:
        statement = _ITEMS.update().where(_ITEMS.c.id == item_id).values(**changes)
        with self._sessions.begin() as session:
            row = session.execute(statement.returning(*_PUBLIC)).mappings().one_or_none()
            return _public_item(row) if row is not None else None
