from sqlalchemy import Row, select, text
from sqlalchemy.orm import Session, sessionmaker

from locate.application.claim_details import ClaimDetails
from locate.application.outbound_ports.claim_reader import ClaimReader
from locate.application.public_item import PublicItem
from locate.domain.claim import ClaimStatus
from locate.domain.item import ItemStatus

_SELECT_CLAIM = select(
    text(
        "c.id, c.author_id, c.item_id, c.applicant_details, c.ownership_evidence, "
        "c.status, c.rejection_reason, i.public_description, i.found_place, "
        "i.found_at, i.status AS item_status"
    )
).select_from(text("claims AS c JOIN items AS i ON i.id = c.item_id"))
_BY_ID = _SELECT_CLAIM.where(text("c.id = :claim_id"))
_BY_ID_AND_AUTHOR = _BY_ID.where(text("c.author_id = :author_id"))
_LIST_CLAIMS = _SELECT_CLAIM.where(
    text("(CAST(:author_id AS bigint) IS NULL OR c.author_id = :author_id)"),
    text("""
        (CAST(:query AS text) = '' OR EXISTS (
            SELECT 1
            FROM unnest(ARRAY[c.applicant_details, c.ownership_evidence,
                              i.public_description, i.found_place]) AS searchable(value)
            WHERE strpos(lower(value COLLATE pg_catalog.pg_unicode_fast),
                         lower(CAST(:query AS text) COLLATE pg_catalog.pg_unicode_fast)) > 0
        ))
    """),
).order_by(text("c.id"))


class PostgresClaimReader(ClaimReader):
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def find_by_id(self, claim_id: int, *, author_id: int | None) -> ClaimDetails | None:
        query = _BY_ID if author_id is None else _BY_ID_AND_AUTHOR
        parameters = {"claim_id": claim_id, "author_id": author_id}
        with self._sessions() as session:
            row = session.execute(query, parameters).one_or_none()
        return self._to_details(row) if row is not None else None

    def find_all(self, *, author_id: int | None, query: str) -> list[ClaimDetails]:
        with self._sessions() as session:
            rows = session.execute(_LIST_CLAIMS, {"author_id": author_id, "query": query})
            return [self._to_details(row) for row in rows]

    @staticmethod
    def _to_details(row: Row) -> ClaimDetails:
        return ClaimDetails(
            id=row.id,
            author_id=row.author_id,
            item_id=row.item_id,
            applicant_details=row.applicant_details,
            ownership_evidence=row.ownership_evidence,
            status=ClaimStatus(row.status),
            rejection_reason=row.rejection_reason,
            item=PublicItem(
                id=row.item_id,
                public_description=row.public_description,
                found_place=row.found_place,
                found_at=row.found_at,
                status=ItemStatus(row.item_status),
            ),
        )
