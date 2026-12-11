from locate.application.outbound_ports.item_repository import ItemReader, ItemWriter
from locate.application.public_item import PublicItem
from locate.application.use_cases.item_catalog import (
    EditItemUseCase,
    ItemWriteForbidden,
    ReadCatalogUseCase,
    RegisterItemUseCase,
)
from locate.domain.item_registration import ItemEdit, NewItem
from locate.domain.user import AuthenticatedUser, UserRole


class ReadCatalogInteractor(ReadCatalogUseCase):
    def __init__(self, items: ItemReader) -> None:
        self._items = items

    def search(self, query: str) -> list[PublicItem]:
        return self._items.search(query)

    def get(self, item_id: int) -> PublicItem | None:
        return self._items.get(item_id)


def require_registration_staff(actor: AuthenticatedUser) -> None:
    if actor.role != UserRole.REGISTRATION_STAFF:
        raise ItemWriteForbidden


class RegisterItemInteractor(RegisterItemUseCase):
    def __init__(self, items: ItemWriter) -> None:
        self._items = items

    def execute(self, actor: AuthenticatedUser, item: NewItem) -> PublicItem:
        require_registration_staff(actor)
        return self._items.add(item)


class EditItemInteractor(EditItemUseCase):
    def __init__(self, items: ItemWriter) -> None:
        self._items = items

    def execute(
        self, actor: AuthenticatedUser, item_id: int, changes: ItemEdit
    ) -> PublicItem | None:
        require_registration_staff(actor)
        return self._items.update(item_id, changes)
