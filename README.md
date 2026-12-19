# API Sentinel

**Automated REST API testing and monitoring platform**

API Sentinel is a developer / QA workspace for defining reusable API tests, executing regression suites, tracking response latency, inspecting assertions, and exporting test evidence. It includes a self-contained demo API, so no third-party service or account is required.

## Tech Stack

- **Backend:** FastAPI, Uvicorn, Pydantic v2, HTTPX
- **Database:** PostgreSQL with **Psycopg 3** (`psycopg[binary,pool]`) and parameterized raw SQL (no ORM)
- **Frontend:** Streamlit, Plotly, Pandas
- **Testing:** Pytest (unit, PostgreSQL repository, live HTTP integration, Streamlit AppTest, monitor CLI)
- **Containers & CI:** Docker Compose (PostgreSQL + FastAPI + Streamlit), GitHub Actions

## Architecture

```mermaid
flowchart LR
    UI[Streamlit dashboard] -->|HTTP| API[FastAPI REST API]
    CLI[Monitor CLI] -->|HTTP| API
    API --> REPO[SQL Repository Layer]
    REPO --> DB[(PostgreSQL / Psycopg 3 Pool)]
    API --> E[Execution and assertion engine]
    E -->|HTTPX| T[Allowlisted target API]
    API --> R[CSV / JSON reports]
    REPO --> R
    CI[GitHub Actions] --> Tests[Pytest + PostgreSQL service]
```

- **`sentinel/api.py`:** Typed Pydantic routes, suite orchestration, report generation, health check, and demo API.
- **`sentinel/db.py`:** Psycopg 3 connection pooling, transaction context manager (commit/rollback), `.env` loading, schema initialization, and database health checks.
- **`sentinel/repository.py`:** Parameterized raw SQL queries (`INSERT`, `SELECT`, `UPDATE`, `DELETE`, `JOIN`, `GROUP BY`, aggregates, pagination, filtering).
- **`schema.sql`:** PostgreSQL DDL with `suites`, `cases`, and `runs` tables, primary keys, foreign keys (`ON DELETE SET NULL` on `runs.case_id` to retain historical snapshots), `UNIQUE`, `NOT NULL`, `CHECK` constraints, `TIMESTAMPTZ` defaults, `JSONB` columns, and indexes.
- **`sentinel/engine.py`:** Executes HTTPX requests with redirects disabled, size/time budgets, and deterministic JSON-path assertions.
- **`dashboard.py` & `styles.py`:** Minimalist enterprise Streamlit UI with Plotly latency trend and pass/fail horizontal bar charts.

## PostgreSQL Setup (Windows 11 / Local)

### 1. Install PostgreSQL

Install PostgreSQL 16+ (e.g., via the [official Windows installer](https://www.postgresql.org/download/windows/)). Ensure the PostgreSQL Windows service is running and note the `postgres` password you configure.

### 2. Create Databases and User

Open `psql` (on Windows typically `C:\Program Files\PostgreSQL\<version>\bin\psql.exe -U postgres`) and run:

```sql
CREATE USER sentinel WITH PASSWORD 'change-me';
CREATE DATABASE api_sentinel OWNER sentinel;
CREATE DATABASE api_sentinel_test OWNER sentinel;
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your local credentials:

```powershell
Copy-Item .env.example .env
```

Key variables:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL DSN for the application database |
| `TEST_DATABASE_URL` | Separate PostgreSQL DSN used by `pytest` (truncated between test runs) |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` | Alternative individual connection fields when `DATABASE_URL` is unset |
| `DB_POOL_MIN_SIZE` / `DB_POOL_MAX_SIZE` | Psycopg 3 connection pool sizing (defaults: `1` / `10`) |
| `SENTINEL_API_URL` | Backend URL used by dashboard and monitor CLI |
| `SENTINEL_DEMO_ORIGIN` | Origin used by `/seed` for demo test definitions |
| `SENTINEL_ALLOWED_ORIGINS` | Comma-separated allowlist of target origins |

Never commit `.env` (it is excluded by `.gitignore`).

### 4. Initialize Schema

The FastAPI backend automatically runs `schema.sql` on startup (`init_db()`). You can also initialize it manually with `psql`:

```powershell
psql "postgresql://sentinel:change-me@127.0.0.1:5432/api_sentinel" -f schema.sql
psql "postgresql://sentinel:change-me@127.0.0.1:5432/api_sentinel_test" -f schema.sql
```

### 5. Migrate Legacy SQLite Data (Optional)

If you have existing data in `data/sentinel.db`, transfer it to PostgreSQL using the included migration script (it preserves the original SQLite file and advances PostgreSQL identity sequences):

```powershell
.\.venv\Scripts\python.exe scripts\migrate_sqlite_to_pg.py --sqlite data\sentinel.db
```

## Quick Start (Windows 11 / PowerShell)

From the `API-Sentinel` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**Terminal 1 — Start FastAPI backend:**
```powershell
.\.venv\Scripts\python.exe -m uvicorn sentinel.api:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — Start Streamlit dashboard:**
```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address 127.0.0.1
```

Open:
- **Dashboard:** http://127.0.0.1:8501
- **Swagger API docs:** http://127.0.0.1:8000/docs
- **Health check (includes DB status):** http://127.0.0.1:8000/health

## Running with Docker Compose

Docker Compose starts PostgreSQL (with persistent volume `postgres-data` and automatic `schema.sql` initialization), the FastAPI backend, and the Streamlit dashboard:

```powershell
docker compose up --build
```

- Dashboard: http://127.0.0.1:8501
- API: http://127.0.0.1:8000
- Stop without deleting database data: `docker compose down`

## Testing

Ensure `TEST_DATABASE_URL` in `.env` (or your environment) points to a dedicated empty test database (`api_sentinel_test`), then run:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

> **Safety:** Never point `TEST_DATABASE_URL` at your production database — test fixtures run `TRUNCATE TABLE runs, cases, suites RESTART IDENTITY CASCADE` against it.

If `TEST_DATABASE_URL` is not set, engine unit tests still run and database/integration tests are skipped with instructions.

## Continuous Monitoring

With the backend running and demo suite loaded:

```powershell
# One-shot (exits with code 1 if any test fails)
.\.venv\Scripts\python.exe -m sentinel.monitor --suite "Demo regression"

# Repeat every 60 seconds
.\.venv\Scripts\python.exe -m sentinel.monitor --suite "Demo regression" --interval 60
```

## API Reference

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Service and PostgreSQL readiness check |
| GET / POST | `/cases` | List (optional `suite`, `limit`, `offset`) / create test definitions |
| PUT / DELETE | `/cases/{id}` | Edit / delete definition (retains run history via `ON DELETE SET NULL`) |
| POST | `/cases/{id}/run` | Execute one test |
| POST | `/suites/{suite}/run` | Execute named suite |
| GET | `/runs?limit=500&offset=0&suite=...` | Paginated execution history |
| GET | `/reports/csv` | Export CSV |
| GET | `/reports/json` | Export JSON |
| POST | `/seed` | Insert missing demo definitions |
| GET | `/docs` | OpenAPI / Swagger UI |

## Project Layout

```text
API-Sentinel/
├── dashboard.py                  # Streamlit UI
├── styles.py                     # Centralized palette, CSS, and Plotly styling
├── schema.sql                    # PostgreSQL schema (tables, constraints, indexes)
├── .env.example                  # Environment variable template
├── scripts/
│   └── migrate_sqlite_to_pg.py   # Legacy SQLite -> PostgreSQL migration script
├── sentinel/
│   ├── api.py                    # FastAPI routes and suite orchestration
│   ├── db.py                     # Psycopg 3 pool, transactions, health check
│   ├── repository.py             # Parameterized raw SQL queries
│   ├── engine.py                 # HTTPX execution and assertions
│   ├── schemas.py                # Pydantic validation
│   ├── demo.py                   # Offline demo API target
│   └── monitor.py                # Repeatable suite monitoring CLI
├── tests/
│   ├── conftest.py               # PostgreSQL test fixtures
│   ├── test_database.py          # CRUD, JOIN, aggregates, rollback, SQLi tests
│   ├── test_engine.py            # Engine and assertion unit tests
│   ├── test_integration.py       # End-to-end HTTP and monitor CLI tests
│   └── test_dashboard.py         # Streamlit AppTest flow
├── .github/workflows/ci.yml
├── Dockerfile
├── compose.yaml
└── requirements.txt
```
