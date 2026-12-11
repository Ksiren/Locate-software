from datetime import datetime
from typing import TypedDict


class NewItem(TypedDict):
    public_description: str
    hidden_features: str
    found_place: str
    found_at: datetime


class ItemEdit(TypedDict, total=False):
    public_description: str
    hidden_features: str
    found_place: str
    found_at: datetime
