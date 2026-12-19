"""PostgreSQL & Psycopg 3 repository tests covering CRUD, transactions, constraints, and SQL safety."""
import httpx
import psycopg
import pytest

from sentinel import db, repository


def _sample_spec(name="Health check", suite="Core", method="GET", url="http://127.0.0.1:8000/demo/health"):
    return {
        "name": name,
        "suite": suite,
        "method": method,
        "url": url,
        "headers": {},
        "body": None,
        "expected_status": 200,
        "max_ms": 1500,
        "checks": [{"path": "status", "operator": "equals", "value": "healthy"}],
    }


def test_db_health_check(pg_conn):
    status = db.check_health()
    assert status["connected"] is True
    assert status["database"]
    assert status["version"]


def test_crud_and_join_lifecycle(pg_conn):
    created = repository.create_case(pg_conn, _sample_spec())
    assert created["id"] == 1
    assert created["suite"] == "Core"

    fetched = repository.get_case(pg_conn, created["id"])
    assert fetched is not None
    assert fetched["name"] == "Health check"
    assert fetched["suite"] == "Core"

    suites = repository.list_suites(pg_conn)
    assert len(suites) == 1 and suites[0]["case_count"] == 1

    updated = repository.update_case(pg_conn, created["id"], _sample_spec(name="Updated health", suite="Core"))
    assert updated["name"] == "Updated health"

    assert repository.delete_case(pg_conn, created["id"]) is True
    assert repository.get_case(pg_conn, created["id"]) is None
    assert repository.delete_case(pg_conn, created["id"]) is False


def test_runs_persistence_pagination_and_on_delete_set_null(pg_conn):
    case = repository.create_case(pg_conn, _sample_spec(name="Alpha", suite="Suite A"))
    for i in range(5):
        repository.insert_run(
            pg_conn,
            case_id=case["id"],
            name=case["name"],
            suite=case["suite"],
            method="GET",
            url=case["url"],
            result={
                "passed": i % 2 == 0,
                "status_code": 200 if i % 2 == 0 else 500,
                "latency_ms": 10.0 + i,
                "assertions": [{"name": "HTTP status", "passed": i % 2 == 0, "detail": "checked"}],
                "error": None,
            },
        )

    page1 = repository.list_runs(pg_conn, limit=2, offset=0, suite="Suite A")
    page2 = repository.list_runs(pg_conn, limit=2, offset=2, suite="Suite A")
    assert len(page1) == 2 and len(page2) == 2
    assert page1[0]["id"] > page1[1]["id"] > page2[0]["id"]

    stats = repository.get_suite_stats(pg_conn)
    assert len(stats) == 1
    assert stats[0]["suite"] == "Suite A"
    assert stats[0]["total_runs"] == 5
    assert stats[0]["passed_runs"] == 3
    assert stats[0]["failed_runs"] == 2

    # Deleting the case preserves historical run snapshots with case_id set to NULL
    assert repository.delete_case(pg_conn, case["id"]) is True
    remaining = repository.list_runs(pg_conn, limit=10, suite="Suite A")
    assert len(remaining) == 5
    assert all(r["case_id"] is None for r in remaining)


def test_transaction_rollback(pg_conn):
    # Ensure a committed row exists first
    with db.connection() as conn:
        repository.create_case(conn, _sample_spec(name="Committed", suite="Txn"))

    with pytest.raises(RuntimeError, match="Simulated failure"):
        with db.connection() as conn:
            repository.create_case(conn, _sample_spec(name="Should rollback", suite="Txn"))
            raise RuntimeError("Simulated failure")

    with db.connection() as conn:
        names = repository.get_case_names_in_suite(conn, "Txn")
    assert names == {"Committed"}


def test_unique_and_check_constraints(pg_conn):
    repository.create_case(pg_conn, _sample_spec(name="Unique case", suite="Constraints"))
    pg_conn.commit()

    with pytest.raises(psycopg.errors.UniqueViolation):
        repository.create_case(pg_conn, _sample_spec(name="Unique case", suite="Constraints"))
    pg_conn.rollback()

    with pytest.raises(psycopg.errors.CheckViolation):
        repository.insert_run(
            pg_conn,
            case_id=None,
            name="Bad method",
            suite="Constraints",
            method="TRACE",
            url="http://127.0.0.1:8000/demo/health",
            result={"passed": False, "status_code": 200, "latency_ms": 5.0, "assertions": [], "error": None},
        )
    pg_conn.rollback()


def test_sql_injection_prevention(pg_conn):
    payload = "' OR 1=1; DROP TABLE runs; --"
    repository.create_case(pg_conn, _sample_spec(name="Safe case", suite="Security"))
    repository.insert_run(
        pg_conn,
        case_id=None,
        name=payload,
        suite="Security",
        method="GET",
        url="http://127.0.0.1:8000/demo/health",
        result={"passed": True, "status_code": 200, "latency_ms": 4.2, "assertions": [], "error": None},
    )

    assert repository.list_runs(pg_conn, suite=payload) == []
    stored = repository.list_runs(pg_conn, suite="Security")
    assert len(stored) == 1
    assert stored[0]["name"] == payload


def test_api_duplicate_case_conflict(live_api):
    spec = {
        "name": "Duplicate check",
        "suite": "Conflicts",
        "url": live_api + "/demo/health",
        "expected_status": 200,
    }
    with httpx.Client(base_url=live_api, timeout=30, trust_env=False) as c:
        first = c.post("/cases", json=spec)
        assert first.status_code == 201
        second = c.post("/cases", json=spec)
        assert second.status_code == 409
        invalid = c.post("/cases", json=spec | {"method": "TRACE"})
        assert invalid.status_code == 422
