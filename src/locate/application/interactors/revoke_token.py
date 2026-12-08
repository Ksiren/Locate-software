from locate.application.outbound_ports.access_token_repository import AccessTokenRepository
from locate.application.use_cases.revoke_token import RevokeTokenUseCase
from locate.domain.access_token import hash_token


class RevokeTokenInteractor(RevokeTokenUseCase):
    def __init__(self, tokens: AccessTokenRepository) -> None:
        self._tokens = tokens

    def execute(self, token: str) -> None:
        self._tokens.delete_by_hash(hash_token(token))
