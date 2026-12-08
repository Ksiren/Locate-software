from abc import ABC, abstractmethod

from locate.domain.user import AuthenticatedUser


class ResolveCurrentUserUseCase(ABC):
    @abstractmethod
    def execute(self, token: str) -> AuthenticatedUser | None: ...
