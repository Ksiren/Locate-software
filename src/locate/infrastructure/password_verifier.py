from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


class PasswordVerifier:
    def __init__(self, hasher: PasswordHasher) -> None:
        self._hasher = hasher
        self._dummy_hash = hasher.hash("")

    def matches(self, password_hash: str | None, password: str) -> bool:
        try:
            stored_hash = self._dummy_hash if password_hash is None else password_hash
            valid = self._hasher.verify(stored_hash, password)
        except (InvalidHashError, VerificationError, UnicodeEncodeError):
            return False
        return valid and password_hash is not None
