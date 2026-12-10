"""Операции с данными для рассмотрения заявок и выдачи."""

from contextlib import AbstractContextManager
from datetime import datetime
from typing import Protocol

from locate.domain.claim import Claim
from locate.domain.issuance import Issuance
from locate.domain.item import Item


class ReviewTransaction(Protocol):
    def get_claim(self, claim_id: int, *, lock: bool = False) -> Claim | None: ...
    def get_item(self, item_id: int, *, lock: bool = False) -> Item | None: ...
    def save_decision(self, claim: Claim) -> None: ...
    def has_issuance(self, item_id: int) -> bool: ...
    def save_item(self, item: Item) -> None: ...
    def add_issuance(
        self, *, item_id: int, claim_id: int, recipient_id: int, staff_id: int, at: datetime
    ) -> Issuance: ...


class ReviewStore(Protocol):
    def transaction(self) -> AbstractContextManager[ReviewTransaction]: ...
