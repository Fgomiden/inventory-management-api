# app/db.py
from collections.abc import Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import settings

pool = ConnectionPool(
    settings.database_url,
    min_size=1,
    max_size=5,
    open=False,                      # abre no startup da API, não no import
    kwargs={"row_factory": dict_row},  # linhas como dict
)


def get_conn() -> Iterator[psycopg.Connection]:
    """Dependência do FastAPI: uma conexão por requisição."""
    with pool.connection() as conn:
        yield conn
