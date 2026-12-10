from typing import Protocol

from locate.application.public_item import PublicItem
from locate.domain.item_registration import ItemEdit, NewItem
from locate.domain.user import AuthenticatedUser


class ReadCatalogUseCase(Protocol):
    def search(self, query: str) -> list[PublicItem]: ...
    def get(self, item_id: int) -> PublicItem | None: ...


class RegisterItemUseCase(Protocol):
    def execute(self, actor: AuthenticatedUser, item: NewItem) -> PublicItem: ...


class EditItemUseCase(Protocol):
    def execute(
        self, actor: AuthenticatedUser, item_id: int, changes: ItemEdit
    ) -> PublicItem | None: ...


class ItemWriteForbidden(Exception):
    pass
