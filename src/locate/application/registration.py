from collections.abc import Callable
from typing import Protocol

from locate.domain.user import UserRole


class UserWriter(Protocol):
    def create_user(self, login: str, password_hash: str, role: UserRole) -> int | None: ...


class LoginAlreadyExists(Exception):
    pass


class RegisterUser:
    def __init__(self, users: UserWriter, hash_password: Callable[[str], str]) -> None:
        self._users = users
        self._hash_password = hash_password

    def execute(self, login: str, password: str) -> int:
        password_hash = self._hash_password(password)
        user_id = self._users.create_user(login, password_hash, UserRole.APPLICANT)
        if user_id is None:
            raise LoginAlreadyExists
        return user_id
