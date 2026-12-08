from dataclasses import dataclass, field

from locate.domain.claim import ClaimStatus


@dataclass(frozen=True, slots=True, kw_only=True)
class ClaimSubmission:
    item_id: int
    applicant_details: str = field(repr=False)
    ownership_evidence: str = field(repr=False)
    status: ClaimStatus = field(default=ClaimStatus.PENDING, init=False)
