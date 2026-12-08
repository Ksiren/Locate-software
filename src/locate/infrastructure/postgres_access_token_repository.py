from dataclasses import asdict
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from locate.application.outbound_ports.access_token_repository import AccessTokenRepository
from locate.domain.access_token import AccessToken
from locate.domain.user import AuthenticatedUser, UserRole

_INSERT_TOKEN = text(
    "INSERT INTO access_tokens (token_hash, user_id, issued_at, expires_at) "
    "VALUES (:token_hash, :user_id, :issued_at, :expires_at)"
)
_FIND_ACTIVE_USER = text(
    "SELECT users.id, users.role FROM access_tokens JOIN users ON users.id = access_tokens.user_id "
    "WHERE access_tokens.token_hash = :token_hash AND access_tokens.expires_at > :now"
)
_DELETE_TOKEN = text("DELETE FROM access_tokens WHERE token_hash = :token_hash")


class PostgresAccessTokenRepository(AccessTokenRepository):
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def save(self, token: AccessToken) -> None:
        with self._sessions.begin() as session:
            session.execute(_INSERT_TOKEN, asdict(token))

    def find_active_user(self, token_hash: str, now: datetime) -> AuthenticatedUser | None:
        with self._sessions() as session:
            params = {"token_hash": token_hash, "now": now}
            row = session.execute(_FIND_ACTIVE_USER, params).one_or_none()
        return AuthenticatedUser(id=row.id, role=UserRole(row.role)) if row is not None else None

    def delete_by_hash(self, token_hash: str) -> None:
        with self._sessions.begin() as session:
            session.execute(_DELETE_TOKEN, {"token_hash": token_hash})
