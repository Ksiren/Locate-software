from locate.application.outbound_ports.claim_reader import ClaimReader
from locate.application.use_cases.get_claim import (
    ClaimDetails,
    ClaimReadingForbidden,
    GetClaimUseCase,
)
from locate.domain.user import AuthenticatedUser, UserRole


class GetClaimInteractor(GetClaimUseCase):
    def __init__(self, claims: ClaimReader) -> None:
        self._claims = claims

    def execute(self, user: AuthenticatedUser, claim_id: int) -> ClaimDetails | None:
        if user.role == UserRole.APPLICANT:
            return self._claims.find_by_id(claim_id, author_id=user.id)
        if user.role == UserRole.RESPONSIBLE_STAFF:
            return self._claims.find_by_id(claim_id, author_id=None)
        raise ClaimReadingForbidden
