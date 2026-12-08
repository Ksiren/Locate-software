from abc import ABC, abstractmethod

from locate.domain.claim_edit import ClaimEdit
from locate.domain.user import AuthenticatedUser


class ClaimEditForbidden(Exception):
    pass


class ClaimNotFound(Exception):
    pass


class EditClaimUseCase(ABC):
    @abstractmethod
    def execute(self, user: AuthenticatedUser, claim_id: int, changes: ClaimEdit) -> None: ...
