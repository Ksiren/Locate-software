from abc import ABC, abstractmethod

from locate.domain.claim_submission import ClaimSubmission


class ClaimRepository(ABC):
    @abstractmethod
    def create_pending_for_held_item(
        self, author_id: int, submission: ClaimSubmission
    ) -> int | None: ...
