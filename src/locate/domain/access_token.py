from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256


def hash_token(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()


@dataclass(frozen=True, slots=True, kw_only=True)
class AccessToken:
    token_hash: str = field(repr=False)
    user_id: int
    issued_at: datetime
    expires_at: datetime
