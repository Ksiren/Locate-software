import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, inspect
from sqlalchemy.exc import IntegrityError

_VERSION_TABLE = "alembic_version"
_TABLES = {_VERSION_TABLE, "users", "access_tokens", "items", "claims", "issuances"}


def test_upgrade_preserves_data_and_downgrade_removes_tables(
    populated_database: Connection, migration_config: Config
) -> None:
    connection = populated_database
    command.upgrade(migration_config, "head")
    assert set(inspect(connection).get_table_names()) == _TABLES
    assert connection.exec_driver_sql("SELECT count(*) FROM claims").scalar_one() == 2
    assert connection.exec_driver_sql("SELECT count(*) FROM access_tokens").scalar_one() == 2
    assert connection.exec_driver_sql("SELECT recipient_id FROM issuances").scalar_one() == 1

    command.downgrade(migration_config, "base")
    assert set(inspect(connection).get_table_names()) == {_VERSION_TABLE}
    command.upgrade(migration_config, "head")
    assert set(inspect(connection).get_table_names()) == _TABLES


def test_rejected_claim_keeps_its_reason(populated_database: Connection) -> None:
    reason = "Описание не совпало"
    stored_reason = populated_database.exec_driver_sql(
        "INSERT INTO claims "
        "(item_id, author_id, applicant_details, ownership_evidence, status, rejection_reason) "
        "VALUES (1, 3, 'Заявитель', 'Описание', 'rejected', %s) RETURNING rejection_reason",
        (reason,),
    ).scalar_one()
    assert stored_reason == reason


@pytest.mark.parametrize(
    ("statement", "sqlstate"),
    [
        ("INSERT INTO users (login, password_hash) VALUES ('reader', 'duplicate')", "23505"),
        ("UPDATE users SET role = 'guest' WHERE id = 1", "23514"),
        ("UPDATE access_tokens SET token_hash = repeat('a', 64) WHERE user_id = 1", "23505"),
        ("UPDATE access_tokens SET token_hash = 'invalid' WHERE user_id = 1", "23514"),
        ("UPDATE access_tokens SET expires_at = issued_at", "23514"),
        ("UPDATE items SET status = 'missing'", "23514"),
        ("UPDATE claims SET author_id = 9999", "23503"),
        ("UPDATE claims SET status = 'missing'", "23514"),
        ("UPDATE claims SET status = 'rejected'", "23514"),
        ("UPDATE claims SET status = 'rejected', rejection_reason = E' \t'", "23514"),
        ("UPDATE claims SET status = 'rejected', rejection_reason = chr(160)", "23514"),
        ("UPDATE claims SET rejection_reason = 'Причина'", "23514"),
        (
            "INSERT INTO issuances (item_id, claim_id, recipient_id, issued_by_id, issued_at) "
            "VALUES (1, 2, 3, 2, now())",
            "23505",
        ),
    ],
)
def test_schema_rejects_invalid_data(
    populated_database: Connection, statement: str, sqlstate: str
) -> None:
    with pytest.raises(IntegrityError) as error, populated_database.begin_nested():
        populated_database.exec_driver_sql(statement)
    assert error.value.orig.sqlstate == sqlstate
