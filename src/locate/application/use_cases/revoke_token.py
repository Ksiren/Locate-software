from abc import ABC, abstractmethod


class RevokeTokenUseCase(ABC):
    @abstractmethod
    def execute(self, token: str) -> None: ...
