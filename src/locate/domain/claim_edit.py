from dataclasses import dataclass, field


class EmptyClaimEdit(ValueError):
    pass


@dataclass(frozen=True, slots=True, kw_only=True)
class ClaimEdit:
    applicant_details: str | None = field(default=None, repr=False)
    ownership_evidence: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.applicant_details is None and self.ownership_evidence is None:
            raise EmptyClaimEdit
