from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from locate.application.outbound_ports.claim_reader import ClaimReader
from locate.application.public_item import PublicItem
from locate.application.use_cases.get_claim import ClaimDetails
from locate.domain.claim import ClaimStatus
from locate.domain.item import ItemStatus

_SELECT_CLAIM = """
    SELECT c.id, c.author_id, c.item_id, c.applicant_details, c.ownership_evidence,
           c.status, c.rejection_reason, i.public_description, i.found_place,
           i.found_at, i.status AS item_status
    FROM claims AS c
    JOIN items AS i ON i.id = c.item_id
    WHERE c.id = :claim_id
"""
_BY_ID = text(_SELECT_CLAIM)
_BY_ID_AND_AUTHOR = text(_SELECT_CLAIM + " AND c.author_id = :author_id")


class PostgresClaimReader(ClaimReader):
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def find_by_id(self, claim_id: int, *, author_id: int | None) -> ClaimDetails | None:
        query = _BY_ID if author_id is None else _BY_ID_AND_AUTHOR
        parameters = {"claim_id": claim_id, "author_id": author_id}
        with self._sessions() as session:
            row = session.execute(query, parameters).one_or_none()
        if row is None:
            return None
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
