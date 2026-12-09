"""Рассмотрение заявки, решение и выдача как три отдельных сценария."""

from datetime import UTC, datetime

from locate.application.outbound_ports.review_store import ReviewStore
from locate.application.use_cases.review import (
    ClaimReview,
    ReviewConflict,
    ReviewForbidden,
    ReviewNotFound,
)
from locate.domain.claim import Claim, ClaimStatus
from locate.domain.issuance import Issuance
from locate.domain.item import ItemStatus
from locate.domain.user import AuthenticatedUser, UserRole


def _require_responsible_staff(actor: AuthenticatedUser) -> None:
    if actor.role != UserRole.RESPONSIBLE_STAFF:
        raise ReviewForbidden("Требуется роль ответственного сотрудника")


class ReviewClaimInteractor:
    def __init__(self, store: ReviewStore) -> None:
        self._store = store

    def execute(self, actor: AuthenticatedUser, claim_id: int) -> ClaimReview:
        _require_responsible_staff(actor)
        with self._store.transaction() as tx:
            claim = tx.get_claim(claim_id)
            if claim is None:
                raise ReviewNotFound("Заявка не найдена")
            item = tx.get_item(claim.item_id)
            if item is None:
                raise ReviewNotFound("Вещь не найдена")
            return ClaimReview(claim, item)


class DecideClaimInteractor:
    def __init__(self, store: ReviewStore) -> None:
        self._store = store

    def execute(
        self,
        actor: AuthenticatedUser,
        claim_id: int,
        decision: ClaimStatus,
        reason: str | None = None,
    ) -> Claim:
        _require_responsible_staff(actor)
        if decision not in (ClaimStatus.APPROVED, ClaimStatus.REJECTED):
            raise ValueError("Решение должно быть approved или rejected")
        if decision == ClaimStatus.REJECTED and (reason is None or not reason.strip()):
            raise ValueError("Нужна причина отказа")
        if decision == ClaimStatus.APPROVED and reason is not None:
            raise ValueError("Причина отказа допустима только при отклонении")
        with self._store.transaction() as tx:
            claim = tx.get_claim(claim_id, lock=True)
            if claim is None:
                raise ReviewNotFound("Заявка не найдена")
            if claim.status != ClaimStatus.PENDING:
                raise ReviewConflict("По заявке уже принято решение")
            decided = claim.approve() if reason is None else claim.reject(reason)
            tx.save_decision(decided)
            return decided


class IssueItemInteractor:
    def __init__(self, store: ReviewStore) -> None:
        self._store = store

    def execute(self, actor: AuthenticatedUser, item_id: int, claim_id: int) -> Issuance:
        _require_responsible_staff(actor)
        with self._store.transaction() as tx:
            # Этот порядок общий для операций, которые блокируют обе строки.
            item = tx.get_item(item_id, lock=True)
            if item is None:
                raise ReviewNotFound("Вещь не найдена")
            claim = tx.get_claim(claim_id, lock=True)
            if claim is None:
                raise ReviewNotFound("Заявка не найдена")
            if claim.item_id != item_id or claim.status != ClaimStatus.APPROVED:
                raise ReviewConflict("Нужна одобренная заявка на эту вещь")
            if item.status != ItemStatus.ON_HOLD or tx.has_issuance(item_id):
                raise ReviewConflict("Вещь уже выдана")

            issuance = tx.add_issuance(
                item_id=item_id,
                claim_id=claim.id,
                recipient_id=claim.author_id,
                staff_id=actor.id,
                at=datetime.now(UTC),
            )
            tx.save_item(item.mark_issued())
            return issuance
