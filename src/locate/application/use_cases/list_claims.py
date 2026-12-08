from abc import ABC, abstractmethod

from locate.application.claim_details import ClaimDetails
from locate.domain.user import AuthenticatedUser


class ListClaimsUseCase(ABC):
    @abstractmethod
    def execute(self, user: AuthenticatedUser, query: str) -> list[ClaimDetails]: ...
