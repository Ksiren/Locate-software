from typing import Annotated

from pydantic import BaseModel, Field

LoginName = Annotated[
    str, Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
]


class CredentialError(BaseModel):
    detail: str
