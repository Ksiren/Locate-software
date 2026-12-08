from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Self

_CLAIM_ALREADY_DECIDED = "По заявке уже принято решение"
_REJECTION_REASON_REQUIRED = "При отклонении заявки нужна причина отказа"
_UNEXPECTED_REJECTION_REASON = "Причина отказа допустима только для отклонённой заявки"


class ClaimStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ClaimAlreadyDecided(ValueError):
    pass


def require_pending_claim(status: ClaimStatus) -> None:
    if status != ClaimStatus.PENDING:
        raise ClaimAlreadyDecided(_CLAIM_ALREADY_DECIDED)


@dataclass(frozen=True, slots=True, kw_only=True)
class Claim:
    id: int
    item_id: int
    author_id: int
    applicant_details: str = field(repr=False)
    ownership_evidence: str = field(repr=False)
    status: ClaimStatus = ClaimStatus.PENDING
    rejection_reason: str | None = None

    def __post_init__(self) -> None:
        if self.status == ClaimStatus.REJECTED:
            if not self.rejection_reason or not self.rejection_reason.strip():
                raise ValueError(_REJECTION_REASON_REQUIRED)
        elif self.rejection_reason is not None:
            raise ValueError(_UNEXPECTED_REJECTION_REASON)

    def approve(self) -> Self:
        require_pending_claim(self.status)
        return replace(self, status=ClaimStatus.APPROVED)

    def reject(self, reason: str) -> Self:
        require_pending_claim(self.status)
        return replace(self, status=ClaimStatus.REJECTED, rejection_reason=reason)
