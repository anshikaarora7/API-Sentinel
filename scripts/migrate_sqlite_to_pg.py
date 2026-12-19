"""One-time migration script to copy data from legacy SQLite to PostgreSQL.

Leaves the original SQLite file untouched. Safe to inspect and verify counts after running.
Usage:
    python scripts/migrate_sqlite_to_pg.py --sqlite data/sentinel.db
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys

from psycopg.types.json import Jsonb

# Ensure project root is importable when invoked directly
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sentinel import db, repository  # noqa: E402


def _parse_ts(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    normalized = value.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def migrate(sqlite_path: Path) -> None:
    if not sqlite_path.exists():
        raise FileNotFoundError(f"SQLite database not found: {sqlite_path}")

    db.init_db()

    sqlite_conn = sqlite3.connect(sqlite_path)
    sqlite_conn.row_factory = sqlite3.Row
    try:
        cases = sqlite_conn.execute("SELECT id, name, suite, spec FROM cases ORDER BY id").fetchall()
        runs = sqlite_conn.execute(
            "SELECT id, case_id, name, suite, method, url, created_at, passed, status_code, latency_ms, assertions, error "
            "FROM runs ORDER BY id"
        ).fetchall()
    finally:
        sqlite_conn.close()

    with db.connection() as pg_conn:
        case_ids_in_pg: set[int] = set()
        cases_migrated = 0
        for row in cases:
            spec = json.loads(row["spec"]) if isinstance(row["spec"], str) else row["spec"]
            suite_id = repository.ensure_suite(pg_conn, row["suite"])
            pg_row = db.fetch_one(
                pg_conn,
                """
                INSERT INTO cases (id, suite_id, name, spec)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
                RETURNING id
                """,
                (row["id"], suite_id, row["name"], Jsonb(spec)),
            )
            case_ids_in_pg.add(int(row["id"]))
            if pg_row:
                cases_migrated += 1

        runs_migrated = 0
        for row in runs:
            assertions = json.loads(row["assertions"]) if isinstance(row["assertions"], str) else (row["assertions"] or [])
            case_id = int(row["case_id"]) if row["case_id"] is not None and int(row["case_id"]) in case_ids_in_pg else None
            pg_row = db.fetch_one(
                pg_conn,
                """
                INSERT INTO runs (
                    id, case_id, name, suite, method, url, created_at,
                    passed, status_code, latency_ms, assertions, error
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
                RETURNING id
                """,
                (
                    row["id"],
                    case_id,
                    row["name"],
                    row["suite"],
                    row["method"],
                    row["url"],
                    _parse_ts(row["created_at"]),
                    bool(row["passed"]),
                    row["status_code"],
                    float(row["latency_ms"]),
                    Jsonb(assertions),
                    row["error"],
                ),
            )
            if pg_row:
                runs_migrated += 1

        # Advance identity sequences to prevent primary key collisions on future inserts.
        for table in ("suites", "cases", "runs"):
            db.execute(
                pg_conn,
                f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), COALESCE((SELECT MAX(id) FROM {table}), 1), (SELECT COUNT(*) > 0 FROM {table}))",
            )

        pg_case_count = db.fetch_one(pg_conn, "SELECT COUNT(*) AS cnt FROM cases")["cnt"]
        pg_run_count = db.fetch_one(pg_conn, "SELECT COUNT(*) AS cnt FROM runs")["cnt"]

    print(f"SQLite source: {len(cases)} cases, {len(runs)} runs")
    print(f"Inserted now:  {cases_migrated} cases, {runs_migrated} runs")
    print(f"PostgreSQL:    {pg_case_count} cases, {pg_run_count} runs")
    print("Original SQLite file was preserved and NOT deleted.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqlite", default="data/sentinel.db", help="Path to the legacy SQLite database")
    args = parser.parse_args()
    try:
        migrate(Path(args.sqlite))
    finally:
        db.close_pool()


if __name__ == "__main__":
    main()
