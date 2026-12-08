from alembic import context
from sqlalchemy import Connection

from locate.infrastructure.postgresql.connection import create_database_engine


def migrate(connection: Connection | None = None) -> None:
    context.configure(connection=connection, dialect_name="postgresql")
    with context.begin_transaction():
        context.run_migrations()


def migrate_online() -> None:
    connection = context.config.attributes.get("connection")
    if connection is not None:
        migrate(connection)
        return

    engine = create_database_engine()
    try:
        with engine.connect() as connection:
            migrate(connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    migrate()
else:
    migrate_online()
