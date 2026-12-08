import re
from collections.abc import Callable
from datetime import datetime

from locate.application.outbound_ports.access_token_repository import AccessTokenRepository
from locate.application.use_cases.resolve_current_user import ResolveCurrentUserUseCase
from locate.domain.access_token import hash_token
from locate.domain.user import AuthenticatedUser

_TOKEN_FORMAT = re.compile(r"[A-Za-z0-9_-]{43}")


class ResolveCurrentUserInteractor(ResolveCurrentUserUseCase):
    def __init__(self, tokens: AccessTokenRepository, now: Callable[[], datetime]) -> None:
        self._tokens = tokens
        self._now = now

    def execute(self, token: str) -> AuthenticatedUser | None:
        if not _TOKEN_FORMAT.fullmatch(token):
            return None
        return self._tokens.find_active_user(hash_token(token), self._now())
