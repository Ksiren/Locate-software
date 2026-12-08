from abc import ABC, abstractmethod

from locate.application.claim_details import ClaimDetails
from locate.domain.user import AuthenticatedUser


class GetClaimUseCase(ABC):
    @abstractmethod
    def execute(self, user: AuthenticatedUser, claim_id: int) -> ClaimDetails | None: ...
