from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from locate.application.outbound_ports.user_repository import UserRepository
from locate.domain.user import UserRole

_INSERT_USER = text(
    "INSERT INTO users (login, password_hash, role) VALUES (:login, :password_hash, :role) "
    "ON CONFLICT (login) DO NOTHING RETURNING id"
)


class PostgresUserRepository(UserRepository):
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def create_user(self, login: str, password_hash: str, role: UserRole) -> int | None:
        with self._sessions.begin() as session:
            result = session.execute(
                _INSERT_USER, {"login": login, "password_hash": password_hash, "role": role.value}
            )
            return result.scalar_one_or_none()
