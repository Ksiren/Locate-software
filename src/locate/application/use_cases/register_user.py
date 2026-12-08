from abc import ABC, abstractmethod


class RegisterUserUseCase(ABC):
    @abstractmethod
    def execute(self, login: str, password: str) -> int: ...


class LoginAlreadyExists(Exception):
    pass
