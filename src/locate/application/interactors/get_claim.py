from locate.application.claim_details import ClaimDetails
from locate.application.outbound_ports.claim_reader import ClaimReader
from locate.application.use_cases.get_claim import GetClaimUseCase
from locate.domain.claim_access import visible_claim_author_id
from locate.domain.user import AuthenticatedUser


class GetClaimInteractor(GetClaimUseCase):
    def __init__(self, claims: ClaimReader) -> None:
        self._claims = claims

    def execute(self, user: AuthenticatedUser, claim_id: int) -> ClaimDetails | None:
        return self._claims.find_by_id(claim_id, author_id=visible_claim_author_id(user))
