from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True, slots=True)
class IssuedToken:
    access_token: str = field(repr=False)
    expires_at: datetime


class IssueTokenUseCase(ABC):
    @abstractmethod
    def execute(self, login: str, password: str) -> IssuedToken | None: ...
