from locate.domain.user import AuthenticatedUser, UserRole


class ClaimReadingForbidden(Exception):
    pass


def visible_claim_author_id(user: AuthenticatedUser) -> int | None:
    if user.role == UserRole.APPLICANT:
        return user.id
    if user.role == UserRole.RESPONSIBLE_STAFF:
        return None
    raise ClaimReadingForbidden
