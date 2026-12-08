from abc import ABC, abstractmethod
from dataclasses import dataclass

from locate.domain.claim import ClaimStatus
from locate.domain.claim_submission import ClaimSubmission
from locate.domain.user import AuthenticatedUser


@dataclass(frozen=True, slots=True, kw_only=True)
class SubmittedClaim:
    id: int
    status: ClaimStatus


class ApplicantRoleRequired(Exception):
    pass


class ItemNotFound(Exception):
    pass


class SubmitClaimUseCase(ABC):
    @abstractmethod
    def execute(self, user: AuthenticatedUser, submission: ClaimSubmission) -> SubmittedClaim: ...
