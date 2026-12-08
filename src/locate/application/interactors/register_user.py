from collections.abc import Callable

from locate.application.outbound_ports.user_repository import UserRepository
from locate.application.use_cases.register_user import LoginAlreadyExists, RegisterUserUseCase
from locate.domain.user import UserRole


class RegisterUserInteractor(RegisterUserUseCase):
    def __init__(
        self, user_repository: UserRepository, hash_password: Callable[[str], str]
    ) -> None:
        self._user_repository = user_repository
        self._hash_password = hash_password

    def execute(self, login: str, password: str) -> int:
        password_hash = self._hash_password(password)
        user_id = self._user_repository.create_user(login, password_hash, UserRole.APPLICANT)
        if user_id is None:
            raise LoginAlreadyExists
        return user_id
