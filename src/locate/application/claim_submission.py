from dataclasses import dataclass, field

from locate.domain.claim import ClaimStatus


@dataclass(frozen=True, slots=True, kw_only=True)
class ClaimSubmission:
    item_id: int
    applicant_details: str = field(repr=False)
    ownership_evidence: str = field(repr=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class SubmittedClaim:
    id: int
    status: ClaimStatus


class ItemNotFound(Exception):
    pass


class ItemNotOnHold(Exception):
    pass
