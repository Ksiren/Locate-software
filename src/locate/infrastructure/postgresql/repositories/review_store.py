"""Транзакционное хранилище рассмотрения заявок для PostgreSQL."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from locate.domain.claim import Claim, ClaimStatus
from locate.domain.issuance import Issuance
from locate.domain.item import Item, ItemStatus


class PostgresReviewStore:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    @contextmanager
    def transaction(self) -> Iterator["PostgresReviewTransaction"]:
        with self._sessions.begin() as session:
            yield PostgresReviewTransaction(session)


class PostgresReviewTransaction:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_claim(self, claim_id: int, *, lock: bool = False) -> Claim | None:
        query = """
            SELECT id, item_id, author_id, applicant_details, ownership_evidence,
                   status, rejection_reason FROM claims WHERE id = :id
        """
        if lock:
            query += " FOR UPDATE"
        row = self._session.execute(text(query), {"id": claim_id}).mappings().one_or_none()
        return None if row is None else Claim(**(dict(row) | {"status": ClaimStatus(row.status)}))

    def get_item(self, item_id: int, *, lock: bool = False) -> Item | None:
        query = """
            SELECT id, public_description, hidden_features, found_place, found_at, status
            FROM items WHERE id = :id
        """
        if lock:
            query += " FOR UPDATE"
        row = self._session.execute(text(query), {"id": item_id}).mappings().one_or_none()
        return None if row is None else Item(**(dict(row) | {"status": ItemStatus(row.status)}))

    def save_decision(self, claim: Claim) -> None:
        self._session.execute(
            text("UPDATE claims SET status = :status, rejection_reason = :reason WHERE id = :id"),
            {"id": claim.id, "status": claim.status.value, "reason": claim.rejection_reason},
        )

    def has_issuance(self, item_id: int) -> bool:
        return bool(
            self._session.execute(
                text("SELECT EXISTS (SELECT 1 FROM issuances WHERE item_id = :id)"),
                {"id": item_id},
            ).scalar_one()
        )

    def save_item(self, item: Item) -> None:
        self._session.execute(
            text("UPDATE items SET status = :status WHERE id = :id"),
            {"id": item.id, "status": item.status.value},
        )

    def add_issuance(
        self, *, item_id: int, claim_id: int, recipient_id: int, staff_id: int, at: datetime
    ) -> Issuance:
        row = (
            self._session.execute(
                text("""
                INSERT INTO issuances (item_id, claim_id, recipient_id, issued_by_id, issued_at)
                VALUES (:item, :claim, :recipient, :staff, :at)
                RETURNING id, item_id, claim_id, recipient_id, issued_by_id, issued_at
            """),
                {
                    "item": item_id,
                    "claim": claim_id,
                    "recipient": recipient_id,
                    "staff": staff_id,
                    "at": at,
                },
            )
            .mappings()
            .one()
        )
        return Issuance(**row)
