"""Контракты сценариев рассмотрения заявки и выдачи вещи."""

from dataclasses import dataclass
from typing import Protocol

from locate.domain.claim import Claim, ClaimStatus
from locate.domain.issuance import Issuance
from locate.domain.item import Item
from locate.domain.user import AuthenticatedUser


class ReviewForbidden(Exception):
    pass


class ReviewNotFound(Exception):
    pass


class ReviewConflict(Exception):
    pass


@dataclass(frozen=True, slots=True)
class ClaimReview:
    claim: Claim
    item: Item


class ReviewClaimUseCase(Protocol):
    def execute(self, actor: AuthenticatedUser, claim_id: int) -> ClaimReview: ...


class DecideClaimUseCase(Protocol):
    def execute(
        self,
        actor: AuthenticatedUser,
        claim_id: int,
        decision: ClaimStatus,
        reason: str | None = None,
    ) -> Claim: ...


class IssueItemUseCase(Protocol):
    def execute(self, actor: AuthenticatedUser, item_id: int, claim_id: int) -> Issuance: ...
