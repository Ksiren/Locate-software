from locate.domain.user import User, UserRole


def test_default_user_role_is_applicant() -> None:
    user = User(id=1, login="reader", password_hash="test-hash")

    assert user.role == UserRole.APPLICANT


def test_only_account_roles_have_stored_values() -> None:
    assert {role.value for role in UserRole} == {
        "applicant",
        "registration_staff",
        "responsible_staff",
    }
