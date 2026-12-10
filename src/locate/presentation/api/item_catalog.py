from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from locate.application.public_item import PublicItem
from locate.application.use_cases.item_catalog import (
    EditItemUseCase,
    ItemWriteForbidden,
    ReadCatalogUseCase,
    RegisterItemUseCase,
)
from locate.presentation.api.current_user import CurrentUser
from locate.presentation.api.item_requests import EditItemRequest, ItemId, RegisterItemRequest
from locate.presentation.api.json_body_route import JsonBodyRoute

_WRITE_FORBIDDEN = "Изменять каталог может только сотрудник регистрации"


def _existing(item: PublicItem | None) -> PublicItem:
    if item is None:
        raise HTTPException(404, "Вещь не найдена")
    return item


def item_catalog_router(
    catalog: ReadCatalogUseCase, register: RegisterItemUseCase, edit: EditItemUseCase
) -> APIRouter:
    router = APIRouter(tags=["items"])
    writes = APIRouter(route_class=JsonBodyRoute)

    @router.get("/items")
    def search(q: Annotated[str, Query(pattern=r"^[^\x00]*$")] = "") -> list[PublicItem]:
        return catalog.search(q)

    @router.get("/items/{item_id}")
    def details(item_id: ItemId) -> PublicItem:
        return _existing(catalog.get(item_id))

    @writes.post("/items", status_code=201)
    def create(body: RegisterItemRequest, actor: CurrentUser) -> PublicItem:
        try:
            return register.execute(actor, body)
        except ItemWriteForbidden:
            raise HTTPException(403, _WRITE_FORBIDDEN) from None

    @writes.patch("/items/{item_id}")
    def update(item_id: ItemId, body: EditItemRequest, actor: CurrentUser) -> PublicItem:
        if not body:
            raise HTTPException(422, "Укажите хотя бы одно поле вещи")
        try:
            return _existing(edit.execute(actor, item_id, body))
        except ItemWriteForbidden:
            raise HTTPException(403, _WRITE_FORBIDDEN) from None

    router.include_router(writes)
    return router
