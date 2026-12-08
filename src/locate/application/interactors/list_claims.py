from locate.application.claim_details import ClaimDetails
from locate.application.outbound_ports.claim_reader import ClaimReader
from locate.application.use_cases.list_claims import ListClaimsUseCase
from locate.domain.claim_access import visible_claim_author_id
from locate.domain.user import AuthenticatedUser


class ListClaimsInteractor(ListClaimsUseCase):
    def __init__(self, claims: ClaimReader) -> None:
        self._claims = claims

    def execute(self, user: AuthenticatedUser, query: str) -> list[ClaimDetails]:
        return self._claims.find_all(author_id=visible_claim_author_id(user), query=query.strip())
