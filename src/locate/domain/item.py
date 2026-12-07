from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from typing import Self

_ITEM_ALREADY_ISSUED = "Вещь уже выдана"


class ItemStatus(StrEnum):
    ON_HOLD = "on_hold"
    ISSUED = "issued"


@dataclass(frozen=True, slots=True, kw_only=True)
class Item:
    id: int
    public_description: str
    hidden_features: str = field(repr=False)
    found_place: str
    found_at: datetime
    status: ItemStatus = ItemStatus.ON_HOLD

    def mark_issued(self) -> Self:
        if self.status != ItemStatus.ON_HOLD:
            raise ValueError(_ITEM_ALREADY_ISSUED)
        return replace(self, status=ItemStatus.ISSUED)
