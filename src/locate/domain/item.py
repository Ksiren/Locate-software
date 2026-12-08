from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from typing import Self

_ITEM_ALREADY_ISSUED = "Вещь уже выдана"


class ItemStatus(StrEnum):
    ON_HOLD = "on_hold"
    ISSUED = "issued"


class ItemNotOnHold(ValueError):
    pass


def require_item_on_hold(status: ItemStatus) -> None:
    if status != ItemStatus.ON_HOLD:
        raise ItemNotOnHold(_ITEM_ALREADY_ISSUED)


@dataclass(frozen=True, slots=True, kw_only=True)
class Item:
    id: int
    public_description: str
    hidden_features: str = field(repr=False)
    found_place: str
    found_at: datetime
    status: ItemStatus = ItemStatus.ON_HOLD

    def mark_issued(self) -> Self:
        require_item_on_hold(self.status)
        return replace(self, status=ItemStatus.ISSUED)
