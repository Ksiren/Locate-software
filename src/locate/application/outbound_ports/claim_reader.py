from abc import ABC, abstractmethod

from locate.application.claim_details import ClaimDetails


class ClaimReader(ABC):
    @abstractmethod
    def find_by_id(self, claim_id: int, *, author_id: int | None) -> ClaimDetails | None: ...

    @abstractmethod
    def find_all(self, *, author_id: int | None, query: str) -> list[ClaimDetails]: ...
