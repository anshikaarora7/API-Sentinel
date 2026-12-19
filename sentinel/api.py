from contextlib import asynccontextmanager
import csv
import io
import json
import os
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
import psycopg

from . import db, repository
from .demo import router
from .engine import execute, validate_target
from .schemas import TestCase


@asynccontextmanager
async def lifespan(app):
    db.init_db()
    try:
        yield
    finally:
        db.close_pool()


app = FastAPI(title="API Sentinel", version="1.0.0", lifespan=lifespan)
app.include_router(router)


@app.get("/health")
def health():
    try:
        db_status = db.check_health()
    except psycopg.Error as exc:
        raise HTTPException(503, f"Database unavailable: {type(exc).__name__}") from exc
    return {"status": "ok", "version": "1.0.0", "database": db_status}


def verify(case: TestCase):
    try:
        validate_target(case.url)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/cases")
def cases(
    suite: str | None = None,
    limit: Annotated[int | None, Query(ge=1, le=10000)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    with db.connection() as conn:
        return repository.list_cases(conn, suite=suite, limit=limit, offset=offset)


@app.post("/cases", status_code=201)
def create_case(spec: TestCase):
    verify(spec)
    try:
        with db.connection() as conn:
            return repository.create_case(conn, spec.model_dump(mode="json"))
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(409, "A test case with this name already exists in the suite") from exc


@app.put("/cases/{case_id}")
def update_case(case_id: int, spec: TestCase):
    verify(spec)
    try:
        with db.connection() as conn:
            updated = repository.update_case(conn, case_id, spec.model_dump(mode="json"))
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(409, "A test case with this name already exists in the suite") from exc
    if not updated:
        raise HTTPException(404, "Test case not found")
    return updated


@app.delete("/cases/{case_id}", status_code=204)
def delete_case(case_id: int):
    with db.connection() as conn:
        deleted = repository.delete_case(conn, case_id)
    if not deleted:
        raise HTTPException(404, "Test case not found")


def run_one(case):
    spec = TestCase.model_validate(case["spec"])
    result = execute(spec)
    with db.connection() as conn:
        return repository.insert_run(
            conn,
            case_id=case["id"],
            name=spec.name,
            suite=spec.suite,
            method=spec.method,
            url=spec.url,
            result=result,
        )


@app.post("/cases/{case_id}/run")
def run_case(case_id: int):
    with db.connection() as conn:
        row = repository.get_case(conn, case_id)
    if row is None:
        raise HTTPException(404, "Test case not found")
    return run_one({"id": row["id"], "spec": row["spec"]})


@app.post("/suites/{suite}/run")
def run_suite(suite: str):
    with db.connection() as conn:
        rows = repository.list_cases(conn, suite=suite)
    if not rows:
        raise HTTPException(404, "Suite not found")
    snapshots = [{"id": r["id"], "spec": {k: v for k, v in r.items() if k != "id"}} for r in rows]
    return [run_one(case) for case in snapshots]


@app.get("/runs")
def runs(
    limit: Annotated[int, Query(ge=1, le=10000)] = 500,
    offset: Annotated[int, Query(ge=0)] = 0,
    suite: str | None = None,
):
    with db.connection() as conn:
        return repository.list_runs(conn, limit=limit, offset=offset, suite=suite)


def csv_safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@app.get("/reports/{format}")
def report(format: str, suite: str | None = None):
    with db.connection() as conn:
        records = repository.list_runs(conn, limit=10000, suite=suite)
    if format == "json":
        return Response(
            json.dumps(records, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=sentinel-results.json"},
        )
    if format != "csv":
        raise HTTPException(400, "Use csv or json")
    fields = ["id", "case_id", "name", "suite", "method", "url", "created_at", "passed", "status_code", "latency_ms", "error", "assertions"]
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for record in records:
        writer.writerow({k: csv_safe(json.dumps(v) if k == "assertions" else v) for k, v in record.items()})
    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sentinel-results.csv"},
    )


@app.post("/seed")
def seed():
    base = os.getenv("SENTINEL_DEMO_ORIGIN", "http://127.0.0.1:8000")
    examples = [
        dict(name="Health endpoint", url=base + "/demo/health", checks=[{"path": "status", "value": "healthy"}]),
        dict(name="User list structure", url=base + "/demo/users", checks=[{"path": "users.0.id", "value": 1}]),
        dict(name="Missing user returns 404", url=base + "/demo/users/999", expected_status=404),
        dict(name="Create valid item", url=base + "/demo/items", method="POST", body={"name": "Notebook", "quantity": 2}, expected_status=201, checks=[{"path": "created", "value": True}]),
        dict(name="Reject invalid quantity", url=base + "/demo/items", method="POST", body={"name": "Notebook", "quantity": 0}, expected_status=422),
        dict(name="Reject missing bearer token", url=base + "/demo/protected", expected_status=401),
    ]
    with db.connection() as conn:
        existing = repository.get_case_names_in_suite(conn, "Demo regression")
        created = []
        for example in examples:
            if example["name"] not in existing:
                spec = TestCase(suite="Demo regression", **example)
                verify(spec)
                created.append(repository.create_case(conn, spec.model_dump(mode="json")))
        return {"created": len(created)}
