from abc import ABC, abstractmethod

from locate.application.claim_submission import ClaimSubmission, SubmittedClaim
from locate.domain.user import AuthenticatedUser


class ApplicantRoleRequired(Exception):
    pass


class SubmitClaimUseCase(ABC):
    @abstractmethod
    def execute(self, user: AuthenticatedUser, submission: ClaimSubmission) -> SubmittedClaim: ...
