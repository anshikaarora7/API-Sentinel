from contextlib import asynccontextmanager
from typing import Annotated
import csv
import io
import json
import os
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from .db import Session, Case, Run, init_db, case_data, run_data, history
from .schemas import TestCase
from .engine import validate_target, execute
from .demo import router

@asynccontextmanager
async def lifespan(app):
    init_db()
    yield

app = FastAPI(title="API Sentinel", version="1.0.0", lifespan=lifespan)
app.include_router(router)

@app.get("/health")
def health():
    return {"status": "ok", "version": "1.0.0"}

def verify(case):
    try:
        validate_target(case.url)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

def insert(session, spec):
    row = Case(name=spec.name, suite=spec.suite, spec=spec.model_dump(mode="json"))
    session.add(row)
    session.flush()
    return case_data(row)

@app.get("/cases")
def cases():
    with Session() as s:
        return [case_data(row) for row in s.scalars(select(Case).order_by(Case.id))]

@app.post("/cases", status_code=201)
def create_case(spec: TestCase):
    verify(spec)
    with Session.begin() as s:
        return insert(s, spec)

@app.put("/cases/{case_id}")
def update_case(case_id: int, spec: TestCase):
    verify(spec)
    with Session.begin() as s:
        row = s.get(Case, case_id)
        if not row:
            raise HTTPException(404, "Test case not found")
        row.name, row.suite, row.spec = spec.name, spec.suite, spec.model_dump(mode="json")
        return case_data(row)

@app.delete("/cases/{case_id}", status_code=204)
def delete_case(case_id: int):
    with Session.begin() as s:
        row = s.get(Case, case_id)
        if not row:
            raise HTTPException(404, "Test case not found")
        s.delete(row)

def run_one(case):
    spec = TestCase.model_validate(case["spec"])
    result = execute(spec)
    with Session.begin() as s:
        row = Run(case_id=case["id"], name=spec.name, suite=spec.suite, method=spec.method, url=spec.url, **result)
        s.add(row)
        s.flush()
        return run_data(row)

@app.post("/cases/{case_id}/run")
def run_case(case_id: int):
    with Session() as s:
        row = s.get(Case, case_id)
        if row is None:
            raise HTTPException(404, "Test case not found")
        snapshot = {"id": row.id, "spec": row.spec}
    return run_one(snapshot)

@app.post("/suites/{suite}/run")
def run_suite(suite: str):
    with Session() as s:
        snapshots = [{"id": r.id, "spec": r.spec} for r in s.scalars(select(Case).where(Case.suite == suite).order_by(Case.id))]
    if not snapshots:
        raise HTTPException(404, "Suite not found")
    return [run_one(case) for case in snapshots]

@app.get("/runs")
def runs(limit: Annotated[int, Query(ge=1, le=10000)] = 500, suite: str | None = None):
    with Session() as s:
        return history(s, limit, suite)

def csv_safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value

@app.get("/reports/{format}")
def report(format: str, suite: str | None = None):
    with Session() as s:
        records = history(s, 10000, suite)
    if format == "json":
        return Response(json.dumps(records, indent=2), media_type="application/json", headers={"Content-Disposition": "attachment; filename=sentinel-results.json"})
    if format != "csv":
        raise HTTPException(400, "Use csv or json")
    fields = ["id","case_id","name","suite","method","url","created_at","passed","status_code","latency_ms","error","assertions"]
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for record in records:
        writer.writerow({k: csv_safe(json.dumps(v) if k == "assertions" else v) for k,v in record.items()})
    return Response(output.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=sentinel-results.csv"})

@app.post("/seed")
def seed():
    base = os.getenv("SENTINEL_DEMO_ORIGIN", "http://127.0.0.1:8000")
    examples = [
        dict(name="Health endpoint", url=base+"/demo/health", checks=[{"path":"status","value":"healthy"}]),
        dict(name="User list structure", url=base+"/demo/users", checks=[{"path":"users.0.id","value":1}]),
        dict(name="Missing user returns 404", url=base+"/demo/users/999", expected_status=404),
        dict(name="Create valid item", url=base+"/demo/items", method="POST", body={"name":"Notebook","quantity":2}, expected_status=201, checks=[{"path":"created","value":True}]),
        dict(name="Reject invalid quantity", url=base+"/demo/items", method="POST", body={"name":"Notebook","quantity":0}, expected_status=422),
        dict(name="Reject missing bearer token", url=base+"/demo/protected", expected_status=401),
    ]
    with Session.begin() as s:
        existing = set(s.scalars(select(Case.name).where(Case.suite=="Demo regression")))
        result = []
        for example in examples:
            if example["name"] not in existing:
                spec = TestCase(suite="Demo regression", **example)
                verify(spec)
                result.append(insert(s, spec))
        return {"created": len(result)}
