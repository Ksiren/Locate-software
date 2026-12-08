from locate.application.outbound_ports.claim_repository import ClaimRepository
from locate.application.use_cases.submit_claim import (
    ApplicantRoleRequired,
    ItemNotFound,
    SubmitClaimUseCase,
    SubmittedClaim,
)
from locate.domain.claim_submission import ClaimSubmission
from locate.domain.user import AuthenticatedUser, UserRole


class SubmitClaimInteractor(SubmitClaimUseCase):
    def __init__(self, claims: ClaimRepository) -> None:
        self._claims = claims

    def execute(self, user: AuthenticatedUser, submission: ClaimSubmission) -> SubmittedClaim:
        if user.role != UserRole.APPLICANT:
            raise ApplicantRoleRequired
        claim_id = self._claims.create_pending_for_held_item(user.id, submission)
        if claim_id is None:
            raise ItemNotFound
        return SubmittedClaim(id=claim_id, status=submission.status)
