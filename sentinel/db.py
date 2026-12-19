"""PostgreSQL connection pooling and transaction management using Psycopg 3."""
from contextlib import contextmanager
import os
from pathlib import Path
from typing import Any, Iterator

from dotenv import load_dotenv
import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# Load variables from .env if present (existing environment variables take precedence).
load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema.sql"

_pool: ConnectionPool | None = None
_pool_dsn: str | None = None


def get_dsn() -> str:
    """Resolve the PostgreSQL connection string from environment variables."""
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return database_url
    host = os.getenv("PGHOST", "127.0.0.1")
    port = os.getenv("PGPORT", "5432")
    dbname = os.getenv("PGDATABASE", "api_sentinel")
    user = os.getenv("PGUSER", "postgres")
    password = os.getenv("PGPASSWORD", "")
    kwargs: dict[str, Any] = {"host": host, "port": port, "dbname": dbname, "user": user}
    if password:
        kwargs["password"] = password
    return make_conninfo(**kwargs)


def get_pool() -> ConnectionPool:
    """Return the shared Psycopg 3 connection pool, creating it if needed."""
    global _pool, _pool_dsn
    dsn = get_dsn()
    if _pool is not None and _pool_dsn != dsn:
        close_pool()
    if _pool is None:
        min_size = int(os.getenv("DB_POOL_MIN_SIZE", "1"))
        max_size = int(os.getenv("DB_POOL_MAX_SIZE", "10"))
        _pool = ConnectionPool(
            conninfo=dsn,
            min_size=min_size,
            max_size=max_size,
            kwargs={"row_factory": dict_row},
            open=True,
        )
        _pool_dsn = dsn
    return _pool


def close_pool() -> None:
    """Close the active connection pool and release resources."""
    global _pool, _pool_dsn
    if _pool is not None:
        _pool.close()
        _pool = None
        _pool_dsn = None


@contextmanager
def connection() -> Iterator[psycopg.Connection]:
    """Yield a pooled connection wrapped in a transaction.

    Commits cleanly on exit and rolls back automatically if an exception occurs.
    """
    pool = get_pool()
    with pool.connection() as conn:
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise


def fetch_all(conn: psycopg.Connection, query: str, params: tuple | dict | None = None) -> list[dict[str, Any]]:
    """Execute a parameterized SELECT query and return all rows as dicts."""
    with conn.cursor() as cur:
        cur.execute(query, params)
        return list(cur.fetchall())


def fetch_one(conn: psycopg.Connection, query: str, params: tuple | dict | None = None) -> dict[str, Any] | None:
    """Execute a parameterized query and return a single row or None."""
    with conn.cursor() as cur:
        cur.execute(query, params)
        return cur.fetchone()


def execute(conn: psycopg.Connection, query: str, params: tuple | dict | None = None) -> int:
    """Execute a parameterized write statement and return affected row count."""
    with conn.cursor() as cur:
        cur.execute(query, params)
        return cur.rowcount


def init_db(schema_path: Path = SCHEMA_PATH) -> None:
    """Initialize PostgreSQL tables and indexes from schema.sql."""
    sql = schema_path.read_text(encoding="utf-8")
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)


def check_health() -> dict[str, Any]:
    """Verify database connectivity and return server status."""
    with connection() as conn:
        row = fetch_one(conn, "SELECT 1 AS ok, current_database() AS database, current_setting('server_version') AS version")
    return {"connected": bool(row and row["ok"] == 1), "database": row["database"] if row else None, "version": row["version"] if row else None}
