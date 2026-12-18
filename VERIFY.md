# Verification record — 18 December 2026

## Environment

Python 3.12.16 on Linux. Direct dependencies installed and used at the versions pinned in requirements.txt.

## Automated checks

Command: `python -m pytest -q`

**32 passed, 0 failed, 1 warning in 5.39 seconds.** The warning is an upstream AnyIO pytest plugin deprecation warning, not an application failure.

- Engine: expected HTTP status and latency assertions, nested JSON equality/existence/containment (including invalid paths and type mismatch), HTTPX transport timeout, non-JSON response, disabled redirects, response-size limit, target allowlist, environment-based authentication and unsafe header rejection.
- Live HTTP integration: starts Uvicorn against a temporary SQLite database, loads six demo cases, executes all six successfully, exercises case CRUD, intentionally fails a case then corrects it, checks retained history, validates CSV/JSON exports, and executes an authenticated demo case.
- Monitoring: one-shot suite CLI exits 0 for six passing tests and 1 for a failing test.
- Dashboard: Streamlit AppTest starts the UI against a real backend, loads demo data, navigates the suite runner, executes tests, prepares exports, navigates the test library and verifies overview metrics.
- Syntax: `python -m compileall -q sentinel dashboard.py` completed successfully.

## Not verified

- Docker is not installed in the verification workspace, so Docker runtime startup/build was not tested.
- GitHub Actions workflow is included but not executed on a remote repository.
- Windows / Antigravity setup instructions are provided; the verification was on Linux, not on a Windows installation.
- UI widgets are exercised via Streamlit AppTest; visual appearance has not been checked in a browser screenshot.
- The CLI periodic loop is implemented, but only single-run exit behavior was automatically tested.
- No production deployment or external API performance benchmark was performed.

The test database is temporary and is not included in the archive. Demo cases are seeded when requested.
