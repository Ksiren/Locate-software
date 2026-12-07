from datetime import UTC, datetime

import pytest

from locate.domain.item import Item


@pytest.fixture
def item_on_hold() -> Item:
    return Item(
        id=10,
        public_description="Часы",
        hidden_features="Гравировка на крышке",
        found_place="Библиотека",
        found_at=datetime(2026, 12, 1, tzinfo=UTC),
    )
