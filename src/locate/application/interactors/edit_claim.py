from locate.application.outbound_ports.claim_repository import ClaimRepository
from locate.application.use_cases.edit_claim import (
    ClaimEditForbidden,
    ClaimNotFound,
    EditClaimUseCase,
)
from locate.domain.claim_edit import ClaimEdit
from locate.domain.user import AuthenticatedUser, UserRole


class EditClaimInteractor(EditClaimUseCase):
    def __init__(self, claims: ClaimRepository) -> None:
        self._claims = claims

    def execute(self, user: AuthenticatedUser, claim_id: int, changes: ClaimEdit) -> None:
        if user.role != UserRole.APPLICANT:
            raise ClaimEditForbidden
        if not self._claims.edit_pending_claim(claim_id, user.id, changes):
            raise ClaimNotFound
