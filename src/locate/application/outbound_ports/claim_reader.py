from abc import ABC, abstractmethod

from locate.application.use_cases.get_claim import ClaimDetails


class ClaimReader(ABC):
    @abstractmethod
    def find_by_id(self, claim_id: int, *, author_id: int | None) -> ClaimDetails | None: ...
