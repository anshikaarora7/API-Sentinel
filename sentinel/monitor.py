"""Run named suites once or periodically; exit 1 for a failed one-off run."""
import argparse
import os
import time
from urllib.parse import quote
import httpx

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", required=True)
    parser.add_argument("--interval", type=int, default=0, help="Seconds between runs; 0 executes once")
    args = parser.parse_args()
    if args.interval and args.interval < 10:
        parser.error("interval must be 0 or at least 10 seconds")
    base = os.getenv("SENTINEL_API_URL","http://127.0.0.1:8000").rstrip("/")
    try:
        while True:
            try:
                res = httpx.post(f"{base}/suites/{quote(args.suite, safe='')}/run", timeout=120, trust_env=False)
                res.raise_for_status()
                results = res.json()
                passed = sum(r["passed"] for r in results)
                print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} | {args.suite}: {passed}/{len(results)} passed", flush=True)
                code = int(passed != len(results))
            except (ValueError, httpx.HTTPError) as exc:
                print(f"Monitor error: {type(exc).__name__}", flush=True)
                code = 1
            if not args.interval:
                return code
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
