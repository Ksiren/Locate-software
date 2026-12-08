from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from locate.application.outbound_ports.user_repository import UserRepository
from locate.domain.user import User, UserRole

_INSERT_USER = text(
    "INSERT INTO users (login, password_hash, role) VALUES (:login, :password_hash, :role) "
    "ON CONFLICT (login) DO NOTHING RETURNING id"
)
_FIND_BY_LOGIN = text("SELECT id, login, password_hash, role FROM users WHERE login = :login")


class PostgresUserRepository(UserRepository):
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def create_user(self, login: str, password_hash: str, role: UserRole) -> int | None:
        with self._sessions.begin() as session:
            result = session.execute(
                _INSERT_USER, {"login": login, "password_hash": password_hash, "role": role.value}
            )
            return result.scalar_one_or_none()

    def find_by_login(self, login: str) -> User | None:
        with self._sessions() as session:
            row = session.execute(_FIND_BY_LOGIN, {"login": login}).one_or_none()
        if row is None:
            return None
        return User(
            id=row.id, login=row.login, password_hash=row.password_hash, role=UserRole(row.role)
        )
