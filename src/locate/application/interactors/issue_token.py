import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from locate.application.outbound_ports.access_token_repository import AccessTokenRepository
from locate.application.outbound_ports.user_repository import UserRepository
from locate.application.use_cases.issue_token import IssuedToken, IssueTokenUseCase
from locate.domain.access_token import AccessToken, hash_token

_TOKEN_LIFETIME = timedelta(hours=48)


class IssueTokenInteractor(IssueTokenUseCase):
    def __init__(
        self,
        users: UserRepository,
        tokens: AccessTokenRepository,
        verify_password: Callable[[str | None, str], bool],
    ) -> None:
        self._users = users
        self._tokens = tokens
        self._verify_password = verify_password

    def execute(self, login: str, password: str) -> IssuedToken | None:
        user = self._users.find_by_login(login)
        password_hash = user.password_hash if user is not None else None
        if not self._verify_password(password_hash, password) or user is None:
            return None
        token = secrets.token_urlsafe(32)
        issued_at = datetime.now(UTC)
        expires_at = issued_at + _TOKEN_LIFETIME
        self._tokens.save(
            AccessToken(
                token_hash=hash_token(token),
                user_id=user.id,
                issued_at=issued_at,
                expires_at=expires_at,
            )
        )
        return IssuedToken(token, expires_at)
