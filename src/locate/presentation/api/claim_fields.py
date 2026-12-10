from typing import Annotated

from fastapi import Path
from pydantic import AfterValidator


def _validate_text(value: str) -> str:
    if not value.strip() or "\0" in value:
        raise ValueError("Требуется непустой текст без нулевого символа")
    value.encode("utf-8")
    return value


ClaimId = Annotated[int, Path(gt=0, le=2**63 - 1)]
RequiredText = Annotated[str, AfterValidator(_validate_text)]
ClaimText = RequiredText
