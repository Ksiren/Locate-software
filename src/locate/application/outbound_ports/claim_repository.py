from abc import ABC, abstractmethod

from locate.application.claim_submission import ClaimSubmission, SubmittedClaim


class ClaimRepository(ABC):
    @abstractmethod
    def create_pending_for_held_item(
        self, author_id: int, submission: ClaimSubmission
    ) -> SubmittedClaim: ...
