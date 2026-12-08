from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from locate.application.public_item import PublicItem
from locate.domain.claim import ClaimStatus
from locate.domain.user import AuthenticatedUser


@dataclass(frozen=True, slots=True, kw_only=True)
class ClaimDetails:
    id: int
    author_id: int
    item_id: int
    applicant_details: str = field(repr=False)
    ownership_evidence: str = field(repr=False)
    status: ClaimStatus
    rejection_reason: str | None = field(repr=False)
    item: PublicItem


class ClaimReadingForbidden(Exception):
    pass


class GetClaimUseCase(ABC):
    @abstractmethod
    def execute(self, user: AuthenticatedUser, claim_id: int) -> ClaimDetails | None: ...
