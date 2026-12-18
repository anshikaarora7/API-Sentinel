"""HTTP execution and deterministic assertion evaluation."""
import os
import re
import time
from urllib.parse import urlsplit
import httpx
from .schemas import TestCase

MAX_BYTES = 1024 * 1024

def origin(url: str):
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("Use an HTTP(S) URL without credentials or fragments")
    return (parsed.scheme, parsed.hostname.lower(), parsed.port or (443 if parsed.scheme == "https" else 80))

def validate_target(url: str):
    allowed = os.getenv("SENTINEL_ALLOWED_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000")
    if origin(url) not in {origin(item.strip()) for item in allowed.split(",") if item.strip()}:
        raise ValueError("Target origin is not allowlisted. See README configuration.")

def resolve_headers(headers):
    def resolve(match):
        key = match.group(1)
        if key not in os.environ:
            raise ValueError(f"Missing environment variable: {key}")
        return os.environ[key]
    return {k: re.sub(r"\$\{([A-Z_][A-Z0-9_]*)\}", resolve, v) for k,v in headers.items()}

def lookup(data, path):
    for segment in path.split("."):
        if isinstance(data, dict):
            data = data[segment]
        elif isinstance(data, list) and segment.isdecimal():
            data = data[int(segment)]
        else:
            raise KeyError(segment)
    return data

def evaluate(case, status, elapsed_ms, payload):
    checks = [
        {"name": "HTTP status", "passed": status == case.expected_status, "detail": f"Expected {case.expected_status}; received {status}"},
        {"name": "Response time", "passed": elapsed_ms <= case.max_ms, "detail": f"{elapsed_ms:.1f} ms; limit {case.max_ms} ms"},
    ]
    for check in case.checks:
        try:
            actual = lookup(payload, check.path)
            if check.operator == "exists":
                ok = True
            elif check.operator == "equals":
                ok = type(actual) is type(check.value) and actual == check.value
            else:
                ok = isinstance(actual, (str, list, dict)) and check.value in actual
            detail = "Condition satisfied" if ok else "Condition did not match"
        except (KeyError, IndexError, TypeError):
            ok, detail = False, "Path missing or incompatible type"
        checks.append({"name": f"{check.path} · {check.operator}", "passed": ok, "detail": detail})
    return checks

def execute(case: TestCase, transport=None):
    status = None
    start = time.perf_counter()
    try:
        validate_target(case.url)
        headers = resolve_headers(case.headers)
        with httpx.Client(timeout=httpx.Timeout(8.0), follow_redirects=False, trust_env=False, transport=transport) as client:
            with client.stream(case.method, case.url, headers=headers, json=case.body) as response:
                status = response.status_code
                raw = bytearray()
                for chunk in response.iter_bytes():
                    raw.extend(chunk)
                    if len(raw) > MAX_BYTES or time.perf_counter() - start > 12:
                        raise ValueError("Response exceeded size or time budget")
            elapsed = round((time.perf_counter() - start) * 1000, 2)
            try:
                import json
                payload = json.loads(raw)
            except (ValueError, UnicodeError):
                payload = None
        results = evaluate(case, status, elapsed, payload)
        return {"status_code": status, "latency_ms": elapsed, "passed": all(x["passed"] for x in results), "assertions": results, "error": None}
    except (httpx.HTTPError, ValueError) as exc:
        # Avoid exposing authorization headers, URLs or response contents in history.
        msg = str(exc) if isinstance(exc, ValueError) and not isinstance(exc, httpx.HTTPError) else type(exc).__name__
        return {"status_code": status, "latency_ms": round((time.perf_counter()-start)*1000, 2), "passed": False, "assertions": [], "error": msg}
