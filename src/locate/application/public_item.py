from dataclasses import dataclass
from datetime import datetime

from locate.domain.item import ItemStatus


@dataclass(frozen=True, slots=True, kw_only=True)
class PublicItem:
    id: int
    public_description: str
    found_place: str
    found_at: datetime
    status: ItemStatus
