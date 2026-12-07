from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class Issuance:
    id: int
    item_id: int
    claim_id: int
    recipient_id: int
    issued_by_id: int
    issued_at: datetime
