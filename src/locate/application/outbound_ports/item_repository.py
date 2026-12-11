from typing import Protocol

from locate.application.public_item import PublicItem
from locate.domain.item_registration import ItemEdit, NewItem


class ItemReader(Protocol):
    def search(self, query: str) -> list[PublicItem]: ...
    def get(self, item_id: int) -> PublicItem | None: ...


class ItemWriter(Protocol):
    def add(self, item: NewItem) -> PublicItem: ...
    def update(self, item_id: int, changes: ItemEdit) -> PublicItem | None: ...
