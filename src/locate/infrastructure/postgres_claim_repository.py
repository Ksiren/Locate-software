from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from locate.application.claim_submission import (
    ClaimSubmission,
    ItemNotFound,
    ItemNotOnHold,
    SubmittedClaim,
)
from locate.application.outbound_ports.claim_repository import ClaimRepository
from locate.domain.claim import ClaimStatus
from locate.domain.item import ItemStatus

_LOCK_ITEM = text("SELECT status FROM items WHERE id = :item_id FOR SHARE")
_INSERT_CLAIM = text(
    "INSERT INTO claims (item_id, author_id, applicant_details, ownership_evidence, status) "
    "VALUES (:item_id, :author_id, :applicant_details, :ownership_evidence, :status) "
    "RETURNING id, status"
)


class PostgresClaimRepository(ClaimRepository):
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def create_pending_for_held_item(
        self, author_id: int, submission: ClaimSubmission
    ) -> SubmittedClaim:
        with self._sessions.begin() as session:
            status = session.scalar(_LOCK_ITEM, {"item_id": submission.item_id})
            if status is None:
                raise ItemNotFound
            if status != ItemStatus.ON_HOLD:
                raise ItemNotOnHold
            row = session.execute(
                _INSERT_CLAIM,
                {
                    "item_id": submission.item_id,
                    "author_id": author_id,
                    "applicant_details": submission.applicant_details,
                    "ownership_evidence": submission.ownership_evidence,
                    "status": ClaimStatus.PENDING.value,
                },
            ).one()
            return SubmittedClaim(id=row.id, status=ClaimStatus(row.status))
