"""Repository module containing all parameterized raw SQL queries."""
from datetime import timezone
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from . import db


def _format_timestamp(value) -> str:
    if value is None:
        return ""
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.isoformat() + "Z"


def format_case(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], **row["spec"]}


def format_run(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "case_id": row["case_id"],
        "name": row["name"],
        "suite": row["suite"],
        "method": row["method"],
        "url": row["url"],
        "passed": row["passed"],
        "status_code": row["status_code"],
        "latency_ms": float(row["latency_ms"]),
        "assertions": row["assertions"] if row["assertions"] is not None else [],
        "error": row["error"],
        "created_at": _format_timestamp(row["created_at"]),
    }


def ensure_suite(conn: psycopg.Connection, name: str) -> int:
    """Return the suite ID, inserting the suite if it does not already exist."""
    row = db.fetch_one(
        conn,
        """
        INSERT INTO suites (name)
        VALUES (%s)
        ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name
        RETURNING id
        """,
        (name,),
    )
    return int(row["id"])


def list_suites(conn: psycopg.Connection) -> list[dict[str, Any]]:
    return db.fetch_all(
        conn,
        """
        SELECT s.id, s.name, s.created_at, COUNT(c.id) AS case_count
        FROM suites s
        LEFT JOIN cases c ON c.suite_id = s.id
        GROUP BY s.id, s.name, s.created_at
        ORDER BY s.name ASC
        """,
    )


def list_cases(
    conn: psycopg.Connection,
    suite: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict[str, Any]]:
    conditions: list[str] = []
    params: list[Any] = []
    if suite:
        conditions.append("s.name = %s")
        params.append(suite)
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    pagination = ""
    if limit is not None:
        pagination = "LIMIT %s OFFSET %s"
        params.extend([limit, offset])

    rows = db.fetch_all(
        conn,
        f"""
        SELECT c.id, c.name, s.name AS suite, c.spec
        FROM cases c
        INNER JOIN suites s ON s.id = c.suite_id
        {where_clause}
        ORDER BY c.id ASC
        {pagination}
        """,
        tuple(params) if params else None,
    )
    return [format_case(row) for row in rows]


def get_case(conn: psycopg.Connection, case_id: int) -> dict[str, Any] | None:
    row = db.fetch_one(
        conn,
        """
        SELECT c.id, c.name, s.name AS suite, c.spec
        FROM cases c
        INNER JOIN suites s ON s.id = c.suite_id
        WHERE c.id = %s
        """,
        (case_id,),
    )
    return row


def get_case_names_in_suite(conn: psycopg.Connection, suite: str) -> set[str]:
    rows = db.fetch_all(
        conn,
        """
        SELECT c.name
        FROM cases c
        INNER JOIN suites s ON s.id = c.suite_id
        WHERE s.name = %s
        """,
        (suite,),
    )
    return {row["name"] for row in rows}


def create_case(conn: psycopg.Connection, spec: dict[str, Any]) -> dict[str, Any]:
    suite_id = ensure_suite(conn, spec["suite"])
    row = db.fetch_one(
        conn,
        """
        INSERT INTO cases (suite_id, name, spec)
        VALUES (%s, %s, %s)
        RETURNING id, name, spec
        """,
        (suite_id, spec["name"], Jsonb(spec)),
    )
    return format_case(row)


def update_case(conn: psycopg.Connection, case_id: int, spec: dict[str, Any]) -> dict[str, Any] | None:
    suite_id = ensure_suite(conn, spec["suite"])
    row = db.fetch_one(
        conn,
        """
        UPDATE cases
        SET suite_id = %s,
            name = %s,
            spec = %s,
            updated_at = NOW()
        WHERE id = %s
        RETURNING id, name, spec
        """,
        (suite_id, spec["name"], Jsonb(spec), case_id),
    )
    return format_case(row) if row else None


def delete_case(conn: psycopg.Connection, case_id: int) -> bool:
    """Delete a test case while preserving historical run snapshots (ON DELETE SET NULL)."""
    affected = db.execute(conn, "DELETE FROM cases WHERE id = %s", (case_id,))
    return affected > 0


def insert_run(
    conn: psycopg.Connection,
    case_id: int | None,
    name: str,
    suite: str,
    method: str,
    url: str,
    result: dict[str, Any],
) -> dict[str, Any]:
    row = db.fetch_one(
        conn,
        """
        INSERT INTO runs (
            case_id, name, suite, method, url, passed, status_code, latency_ms, assertions, error
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id, case_id, name, suite, method, url, created_at, passed, status_code, latency_ms, assertions, error
        """,
        (
            case_id,
            name,
            suite,
            method,
            url,
            bool(result["passed"]),
            result["status_code"],
            float(result["latency_ms"]),
            Jsonb(result.get("assertions", [])),
            result.get("error"),
        ),
    )
    return format_run(row)


def list_runs(
    conn: psycopg.Connection,
    limit: int = 500,
    offset: int = 0,
    suite: str | None = None,
) -> list[dict[str, Any]]:
    params: list[Any] = []
    where_clause = ""
    if suite:
        where_clause = "WHERE suite = %s"
        params.append(suite)
    params.extend([limit, offset])

    rows = db.fetch_all(
        conn,
        f"""
        SELECT id, case_id, name, suite, method, url, created_at, passed, status_code, latency_ms, assertions, error
        FROM runs
        {where_clause}
        ORDER BY id DESC
        LIMIT %s OFFSET %s
        """,
        tuple(params),
    )
    return [format_run(row) for row in rows]


def get_suite_stats(conn: psycopg.Connection) -> list[dict[str, Any]]:
    """Aggregate execution statistics per suite using GROUP BY and filter aggregates."""
    rows = db.fetch_all(
        conn,
        """
        SELECT
            suite,
            COUNT(*) AS total_runs,
            COUNT(*) FILTER (WHERE passed) AS passed_runs,
            COUNT(*) FILTER (WHERE NOT passed) AS failed_runs,
            ROUND(AVG(latency_ms)::numeric, 2) AS avg_latency_ms,
            MAX(created_at) AS last_run_at
        FROM runs
        GROUP BY suite
        ORDER BY suite ASC
        """,
    )
    return [
        {
            "suite": row["suite"],
            "total_runs": int(row["total_runs"]),
            "passed_runs": int(row["passed_runs"]),
            "failed_runs": int(row["failed_runs"]),
            "avg_latency_ms": float(row["avg_latency_ms"]) if row["avg_latency_ms"] is not None else 0.0,
            "last_run_at": _format_timestamp(row["last_run_at"]),
        }
        for row in rows
    ]
