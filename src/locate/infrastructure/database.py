import os

from sqlalchemy import Engine, create_engine, make_url

_DATABASE_URL_VARIABLE = "LOCATE_DATABASE_URL"
_POSTGRES_DRIVER = "postgresql+psycopg"
_UNSUPPORTED_DRIVER = "Для Locate укажи URL PostgreSQL с драйвером psycopg"


def create_database_engine(database_url: str | None = None) -> Engine:
    url = make_url(database_url if database_url is not None else os.environ[_DATABASE_URL_VARIABLE])
    if url.drivername not in ("postgresql", _POSTGRES_DRIVER):
        raise ValueError(_UNSUPPORTED_DRIVER)
    return create_engine(
        url.set(drivername=_POSTGRES_DRIVER),
        isolation_level="READ COMMITTED",
        hide_parameters=True,
    )
