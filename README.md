# API Sentinel

**Automated REST API testing and monitoring platform**

API Sentinel is a local developer / QA workspace for defining reusable API tests, executing regression suites, tracking response latency, inspecting assertions, and exporting test evidence. It includes a self-contained demo API, so no third-party service or account is required.

## Quick start (Windows 11 / PowerShell)

1. Extract the ZIP, open the inner `API-Sentinel` folder in Antigravity IDE or VS Code. Open its integrated PowerShell terminal.
2. Install Python 3.12 (64-bit appropriate to your CPU) if needed. Check with `py -3.12 --version`. If your installation uses `python` instead of `py`, substitute that command.
3. From the project root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

You do not need to activate the virtual environment or change PowerShell execution policies. Use the virtual environment executable directly.

4. **Terminal 1** — keep the backend running:

```powershell
.\.venv\Scripts\python.exe -m uvicorn sentinel.api:app --host 127.0.0.1 --port 8000
```

5. **Terminal 2** — keep the dashboard running:

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address 127.0.0.1
```

Open [Dashboard](http://127.0.0.1:8501) and [Swagger API docs](http://127.0.0.1:8000/docs). For the first run, click **Load demo suite** in the sidebar, open **Suite runner**, choose **Demo regression**, then click **Run 6 tests**. Return to Overview to see the charts.

Use Ctrl+C in each terminal to stop. Test definitions and results are retained in `data/sentinel.db`, not in Git.

### Antigravity IDE workflow

- Open the extracted project root (the folder containing README.md and requirements.txt).
- Open two integrated terminals, both at the project root; run the commands above.
- If an interpreter selector is available, select `.venv\Scripts\python.exe`.
- Run and inspect tests before making changes. Request focused changes (e.g. "add a response header assertion, then write regression tests") instead of blindly regenerating the application.
- Open the localhost URLs in your browser and verify the behavior yourself.
- Before committing, inspect the diff and rerun pytest.

## Linux / macOS quick start

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python -m uvicorn sentinel.api:app --host 127.0.0.1 --port 8000
# In another terminal:
.venv/bin/python -m streamlit run dashboard.py --server.address 127.0.0.1
```

## Architecture

```mermaid
flowchart LR
    UI[Streamlit dashboard] -->|HTTP| API[FastAPI REST API]
    CLI[Monitor CLI] -->|HTTP| API
    API --> DB[(SQLite / SQLAlchemy)]
    API --> E[Execution and assertion engine]
    E -->|HTTPX| T[Allowlisted target API]
    API --> R[CSV / JSON reports]
    DB --> R
    CI[GitHub Actions] --> Tests[Pytest unit + integration + dashboard tests]
```

- **Dashboard:** Streamlit UI, Plotly latency trend and outcome chart; test CRUD, suite runner, run inspection, downloadable reports.
- **API:** typed Pydantic inputs; CRUD endpoints, suite execution, report generation, demo API.
- **Engine:** executes HTTPX requests, stores pass/fail, HTTP status, elapsed time and per-assertion outcome. Redirects are disabled; transport errors are captured.
- **Database:** SQLAlchemy ORM with SQLite. A test definition stores its request and expectations. Run records store snapshots of identifying fields and assertion outcomes, so deleting a definition does not delete past results.
- **Monitoring:** foreground Python CLI runs a single suite or periodically runs it and persists each result through the API.
- **Testing:** pytest parameterized engine tests, live HTTP end-to-end integration tests, Streamlit AppTest flow, and monitor exit-code tests.

## Demo suite

| Case | Expected |
|---|---|
| Health endpoint | 200 and status=healthy |
| User list structure | 200 and users.0.id=1 |
| Missing user | 404 |
| Create valid item | 201 and created=true |
| Reject invalid quantity | 422 |
| Reject missing bearer token | 401 |

All six should pass, because expected negative responses are successful assertions. The demo API is stateless; the item endpoint validates and echoes submitted data, rather than storing items.

### Prove a failure path

1. In Test library, select **New test**. Name: `Incorrect status expectation`; suite: `Manual demo`.
2. Method: GET, endpoint: `http://127.0.0.1:8000/demo/health`, expected status: 500, max latency: 1500 ms, headers: `{}`, body: `null`, assertions: `[]`.
3. Save, select the saved definition, and run it. It should fail. Inspect the result in Run history & reports.
4. Edit the expected status to 200 and run again. It should pass. Both records remain.
5. In Run history & reports click **Prepare CSV and JSON exports**, then download both formats.

## Test definition features

Supported methods: GET, POST, PUT, PATCH, DELETE, HEAD and OPTIONS. JSON bodies are optional. To validate nested response fields, use a dot-separated path with array indices:

```json
[
  {"path":"users.0.id","operator":"equals","value":1},
  {"path":"users.0.name","operator":"contains","value":"sh"},
  {"path":"users.1","operator":"exists"}
]
```

Equality checks are type-sensitive. Contains applies to strings, arrays and object keys. Status, latency and all JSON assertions must pass for an execution to pass. Non-JSON responses can still be tested using status and latency.

### Allow additional APIs

Only test services you own or are explicitly authorized to test. Set the origin list in the **backend terminal before startup** and restart the API. Include scheme and port where needed, not endpoint paths. Example:

```powershell
$env:SENTINEL_ALLOWED_ORIGINS="http://127.0.0.1:8000,https://your-authorized-api.example"
```

The demo origin must remain included for the demo suite. For Docker, edit the API service's environment in compose.yaml. Internal network endpoints should only be explicitly allowed for a trusted local environment.

### Authentication

Set an environment variable in the backend terminal and restart the server. Use this demo-only token for the protected demo endpoint:

```powershell
$env:DEMO_API_TOKEN="demo-token"
```

Test `GET http://127.0.0.1:8000/demo/protected`, expected 200, headers:

```json
{"Authorization":"Bearer ${DEMO_API_TOKEN}"}
```

For API key headers, use `{"X-API-Key":"${MY_API_KEY}"}`. The engine resolves the placeholder only during execution. Missing variables produce failed executions. Do not paste real tokens, sensitive payloads or secret URL query parameters into test definitions, since inputs are stored locally in plain SQLite.

## Continuous monitoring

With the backend running and demo suite loaded, open a third terminal:

```powershell
# One-shot (returns exit code 1 if a test fails)
.\.venv\Scripts\python.exe -m sentinel.monitor --suite "Demo regression"
# Repeat every 60 seconds after each suite completes
.\.venv\Scripts\python.exe -m sentinel.monitor --suite "Demo regression" --interval 60
```

Stop with Ctrl+C. The dashboard reads the persisted runs; refresh Overview to see new results. This is foreground monitoring, not a background Windows service or alerting system. You may schedule a one-shot command in Windows Task Scheduler, using the venv executable as Program, `-m sentinel.monitor --suite "Demo regression"` as arguments, and project root as Start in. The backend must already be running.

## API reference

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Service readiness |
| GET / POST | /cases | List / create test definitions |
| PUT / DELETE | /cases/{id} | Edit / delete definition |
| POST | /cases/{id}/run | Execute one test |
| POST | /suites/{suite}/run | Execute named suite |
| GET | /runs?limit=500&suite=... | History |
| GET | /reports/csv | Export CSV |
| GET | /reports/json | Export JSON |
| POST | /seed | Insert missing demo definitions |
| GET | /docs | OpenAPI / Swagger UI |

Report endpoints accept an optional `suite` parameter. Reports return at most the latest 10,000 matching runs. The dashboard uses the latest 500 executions for analytics.

## Docker Desktop

Install and start Docker Desktop with Linux containers. From the project root:

```powershell
docker compose up --build
```

Open http://127.0.0.1:8501. Backend is at http://127.0.0.1:8000. Compose uses a named volume to persist SQLite data. Stop with `docker compose down` (does not delete the volume). Do not use `down -v` unless intentionally deleting your run data.

Docker configuration is provided; Docker runtime build/start was not exercised in the verification environment.

## GitHub Actions / publish your portfolio

Create a new **empty** GitHub repository named `api-sentinel` in your account. Do not initialize the remote with README if you will push this project directly.

```powershell
git init
git add .
git status
git commit -m "Build API Sentinel automated API testing platform"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/api-sentinel.git
git push -u origin main
```

Open the Actions tab. The included workflow installs dependencies, runs pytest and builds the Docker Compose images on pushes and pull requests. Confirm the first remote workflow passes before claiming GitHub CI verification. No GitHub repository or hosted deployment is created by this ZIP.

Add screenshots after running the dashboard locally: Overview after a mix of passes and failures, Test library, Suite runner, and an assertion-level history view. Update README with your GitHub link, and describe any improvements you personally implement.

## Configuration

| Environment variable | Default |
|---|---|
| SENTINEL_API_URL | http://127.0.0.1:8000 (dashboard & CLI) |
| SENTINEL_DEMO_ORIGIN | http://127.0.0.1:8000 |
| SENTINEL_ALLOWED_ORIGINS | http://127.0.0.1:8000,http://localhost:8000 |
| SENTINEL_DB_PATH | data/sentinel.db |

## Project layout

```text
API-Sentinel/
├── dashboard.py
├── sentinel/
│   ├── api.py           # routes and suite orchestration
│   ├── db.py            # ORM model and persistence
│   ├── engine.py        # HTTP execution and assertions
│   ├── schemas.py       # validation
│   ├── demo.py          # offline demo target
│   └── monitor.py       # repeatable suite CLI
├── tests/
├── .github/workflows/ci.yml
├── .streamlit/config.toml
├── Dockerfile
├── compose.yaml
├── requirements.txt
└── README.md
```

## Limitations and scope

Designed for a single-user local portfolio demo. There is no platform login/RBAC, encrypted secret store, remote alerting, distributed job queue, or production-grade SSRF protection. Keep the application bound to localhost. Allowlist configuration is trusted; public hosting would require authentication, network-layer egress controls and stricter request limits. No response body or resolved headers are persisted in history, but definitions may contain sensitive values; use placeholders and sanitized test data. Suites run sequentially; very large or slow suites can exceed the client's 120-second wait. Response time is an end-to-end client measurement including connection/read overhead, **not load testing** or a standardized server benchmark. Requests have an 8-second HTTPX per-operation timeout, response limit of 1 MiB, and an additional elapsed-time budget checked as chunks arrive. These are not a hard wall-clock deadline. No fake uptime or performance metrics are supplied.

## Interview talking points

- What is the difference between a negative test and a failed test?
- How does the HTTP execution engine handle timeouts and unexpected status codes?
- Why are test definitions separate from run records?
- How does SQLAlchemy map objects to SQLite tables?
- Why use mocked HTTP transports for unit testing and a real server for integration testing?
- How are credentials resolved without putting real bearer tokens into saved cases?
- What happens if a suite fails in the monitoring CLI?
- How would you evolve this into a secure multi-tenant production service?

## Resume entry (after running and understanding the project)

**API Sentinel — Automated REST API Testing & Monitoring Platform** | Python, FastAPI, Streamlit, HTTPX, SQLite, SQLAlchemy, Pytest, Plotly

- Implemented reusable REST API test cases and regression suites with HTTP status, JSON-path and response-latency assertions, and positive/negative scenario coverage.
- Built a Streamlit/Plotly dashboard backed by FastAPI and SQLAlchemy for persistent execution history, latency trends, pass/fail analytics and CSV/JSON report exports.
- Added a periodic suite-monitoring CLI, Docker Compose configuration and GitHub Actions test workflow; validated the application with automated engine, live API integration and dashboard interaction tests.

See VERIFY.md for the measured verification result. Do not claim deployment, a passed remote CI run, production security, or a performance improvement that has not been demonstrated.
