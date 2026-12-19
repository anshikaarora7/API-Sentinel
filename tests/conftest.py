import os
import socket
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
import httpx
import psycopg
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _get_test_db_url() -> str:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip(
            "TEST_DATABASE_URL is not set. Configure a separate PostgreSQL test database "
            "in .env or the environment (see .env.example) to run database and integration tests."
        )
    return url


def _reset_database(dsn: str) -> None:
    schema_sql = (PROJECT_ROOT / "schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(schema_sql)
            cur.execute("TRUNCATE TABLE runs, cases, suites RESTART IDENTITY CASCADE")


@pytest.fixture(scope="session")
def test_db_url() -> str:
    return _get_test_db_url()


@pytest.fixture
def pg_conn(test_db_url, monkeypatch):
    """Provide a clean PostgreSQL database and pooled db module pointing at TEST_DATABASE_URL."""
    from sentinel import db

    _reset_database(test_db_url)
    monkeypatch.setenv("DATABASE_URL", test_db_url)
    db.close_pool()
    try:
        with db.connection() as conn:
            yield conn
    finally:
        db.close_pool()


@pytest.fixture(scope="module")
def live_api(tmp_path_factory, test_db_url):
    _reset_database(test_db_url)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    temp = tmp_path_factory.mktemp("sentinel")
    env = os.environ | {
        "DATABASE_URL": test_db_url,
        "SENTINEL_DEMO_ORIGIN": base,
        "SENTINEL_ALLOWED_ORIGINS": base,
        "DEMO_API_TOKEN": "demo-token",
    }
    log = (temp / "server.log").open("w+")
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "sentinel.api:app", "--host", "127.0.0.1", "--port", str(port)],
        env=env,
        cwd=PROJECT_ROOT,
        stdout=log,
        stderr=log,
    )
    try:
        for _ in range(100):
            try:
                if httpx.get(base + "/health", timeout=1, trust_env=False).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            if process.poll() is not None:
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("API did not start")
        if process.poll() is not None:
            log.seek(0)
            raise RuntimeError(log.read())
        yield base
    finally:
        process.terminate()
        process.wait(timeout=10)
        log.close()
