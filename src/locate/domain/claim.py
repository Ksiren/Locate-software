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
        self._require_pending()
        return replace(self, status=ClaimStatus.APPROVED)

    def reject(self, reason: str) -> Self:
        self._require_pending()
        return replace(self, status=ClaimStatus.REJECTED, rejection_reason=reason)

    def _require_pending(self) -> None:
        if self.status != ClaimStatus.PENDING:
            raise ValueError(_CLAIM_ALREADY_DECIDED)
