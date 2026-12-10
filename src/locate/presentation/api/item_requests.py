from datetime import UTC, datetime
from typing import Annotated, TypedDict

from fastapi import Path
from pydantic import AwareDatetime, ConfigDict, Field, with_config

from locate.presentation.api.claim_fields import RequiredText

ItemId = Annotated[int, Path(gt=0, le=2**63 - 1)]
FoundAt = Annotated[
    AwareDatetime,
    Field(ge=datetime(1, 1, 2, tzinfo=UTC), lt=datetime(9999, 12, 31, tzinfo=UTC)),
]


@with_config(ConfigDict(extra="forbid"))
class RegisterItemRequest(TypedDict):
    public_description: RequiredText
    hidden_features: RequiredText
    found_place: RequiredText
    found_at: FoundAt


@with_config(ConfigDict(extra="forbid", json_schema_extra={"minProperties": 1}))
class EditItemRequest(TypedDict, total=False):
    public_description: RequiredText
    hidden_features: RequiredText
    found_place: RequiredText
    found_at: FoundAt
