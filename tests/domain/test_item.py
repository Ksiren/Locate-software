from dataclasses import replace

import pytest

from locate.domain.item import Item, ItemStatus


def test_an_item_on_hold_can_be_issued_once(item_on_hold: Item) -> None:
    assert item_on_hold.status == ItemStatus.ON_HOLD
    issued_item = item_on_hold.mark_issued()
    assert issued_item == replace(item_on_hold, status=ItemStatus.ISSUED)
    with pytest.raises(ValueError):
        issued_item.mark_issued()
