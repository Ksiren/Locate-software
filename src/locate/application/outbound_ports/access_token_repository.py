from abc import ABC, abstractmethod
from datetime import datetime

from locate.domain.access_token import AccessToken
from locate.domain.user import AuthenticatedUser


class AccessTokenRepository(ABC):
    @abstractmethod
    def save(self, token: AccessToken) -> None: ...

    @abstractmethod
    def find_active_user(self, token_hash: str, now: datetime) -> AuthenticatedUser | None: ...

    @abstractmethod
    def delete_by_hash(self, token_hash: str) -> None: ...
