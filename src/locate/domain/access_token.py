import re
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256

_TOKEN_FORMAT = re.compile(r"[A-Za-z0-9_-]{43}")


def has_token_format(token: str) -> bool:
    return _TOKEN_FORMAT.fullmatch(token) is not None


def hash_token(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()


@dataclass(frozen=True, slots=True, kw_only=True)
class AccessToken:
    token_hash: str = field(repr=False)
    user_id: int
    issued_at: datetime
    expires_at: datetime
