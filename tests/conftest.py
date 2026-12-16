import os
from pathlib import Path

import psycopg
import pytest
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
TEST_DB_NAME = "inventory_test"


def _base_database_url() -> str:
    url = os.environ.get("DATABASE_URL") or dotenv_values(ROOT / ".env").get("DATABASE_URL")
    if not url:
        pytest.exit("DATABASE_URL not found in the environment or in .env", returncode=2)
    return url


_BASE_URL = _base_database_url()
TEST_DATABASE_URL = make_conninfo(_BASE_URL, dbname=TEST_DB_NAME)
ADMIN_URL = make_conninfo(_BASE_URL, dbname="postgres")  # para CREATE/DROP DATABASE

# DEVE vir antes de qualquer "import app...": settings e pool são criados no import.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL


def _schema_files() -> list[Path]:
    """Schema, triggers e views, em ordem. O seed fica de fora de propósito."""
    return [p for p in sorted(SQL_DIR.glob("*.sql")) if "seed" not in p.name]


@pytest.fixture(scope="session")
def database():
    """Recria o banco de testes do zero uma vez por sessão do pytest."""
    # Trava de segurança: se algo importou app.config antes do override acima,
    # a API apontaria para o banco de desenvolvimento. Melhor abortar.
    from app.config import settings

    assert settings.database_url == TEST_DATABASE_URL, (
        "app.config was imported before conftest.py set DATABASE_URL; "
        "refusing to run tests against a non-test database"
    )

    with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
        name = sql.Identifier(TEST_DB_NAME)
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(name))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(name))

    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as conn:
        for path in _schema_files():
            conn.execute(path.read_text(encoding="utf-8"))

    yield TEST_DATABASE_URL


@pytest.fixture
def clean_tables(database):
    """Estado limpo antes de cada teste (ids voltam a 1)."""
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("TRUNCATE products, inventory_movements RESTART IDENTITY CASCADE")


@pytest.fixture
def db(clean_tables, database):
    """Conexão direta ao banco de testes, em autocommit, para montar e conferir dados."""
    with psycopg.connect(database, autocommit=True, row_factory=dict_row) as conn:
        yield conn


@pytest.fixture
def make_product(db):
    """Cria produtos pelo banco. O saldo inicial nasce de um movimento IN, nunca direto."""

    def _make(sku="SKU-T1", name="Test product", price="10.00", min_quantity=5, quantity=0):
        row = db.execute(
            """
            INSERT INTO products (sku, name, price, min_quantity)
            VALUES (%s, %s, %s, %s) RETURNING *
            """,
            (sku, name, price, min_quantity),
        ).fetchone()
        if quantity:
            db.execute(
                "INSERT INTO inventory_movements (product_id, type, quantity) VALUES (%s, 'IN', %s)",
                (row["id"], quantity),
            )
            row = db.execute("SELECT * FROM products WHERE id = %s", (row["id"],)).fetchone()
        return row

    return _make


@pytest.fixture(scope="session")
def _app_client(database):
    """Um único TestClient por sessão: o lifespan abre o pool uma vez só."""
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def client(_app_client, clean_tables):
    """Cliente HTTP da API, com tabelas limpas."""
    return _app_client
