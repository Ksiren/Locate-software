from dataclasses import dataclass, field
from enum import StrEnum


class UserRole(StrEnum):
    APPLICANT = "applicant"
    REGISTRATION_STAFF = "registration_staff"
    RESPONSIBLE_STAFF = "responsible_staff"


@dataclass(frozen=True, slots=True, kw_only=True)
class AuthenticatedUser:
    id: int
    role: UserRole


@dataclass(frozen=True, slots=True, kw_only=True)
class User:
    id: int
    login: str
    password_hash: str = field(repr=False)
    role: UserRole = UserRole.APPLICANT
