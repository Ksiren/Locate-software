from abc import ABC, abstractmethod

from locate.domain.user import User, UserRole


class UserRepository(ABC):
    @abstractmethod
    def create_user(self, login: str, password_hash: str, role: UserRole) -> int | None: ...

    @abstractmethod
    def find_by_login(self, login: str) -> User | None: ...
