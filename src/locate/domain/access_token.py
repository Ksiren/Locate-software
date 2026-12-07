from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class AccessToken:
    token_hash: str = field(repr=False)
    user_id: int
    issued_at: datetime
    expires_at: datetime
