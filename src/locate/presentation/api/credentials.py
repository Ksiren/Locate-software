from typing import Annotated

from pydantic import Field

from locate.presentation.api.schemas import ErrorResponse

LoginName = Annotated[
    str, Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
]


class CredentialError(ErrorResponse):
    pass
