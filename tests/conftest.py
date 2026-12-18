import os
import socket
import subprocess
import sys
import time
from pathlib import Path
import httpx
import pytest

@pytest.fixture(scope="module")
def live_api(tmp_path_factory):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    temp = tmp_path_factory.mktemp("sentinel")
    env = os.environ | {"SENTINEL_DB_PATH":str(temp/"test.db"), "SENTINEL_DEMO_ORIGIN":base, "SENTINEL_ALLOWED_ORIGINS":base, "DEMO_API_TOKEN":"demo-token"}
    log = (temp/"server.log").open("w+")
    process = subprocess.Popen([sys.executable,"-m","uvicorn","sentinel.api:app","--host","127.0.0.1","--port",str(port)], env=env, cwd=Path(__file__).resolve().parents[1], stdout=log, stderr=log)
    try:
        for _ in range(100):
            try:
                if httpx.get(base+"/health", timeout=1, trust_env=False).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            if process.poll() is not None:
                break
            time.sleep(.1)
        else:
            raise RuntimeError("API did not start")
        if process.poll() is not None:
            log.seek(0)
            raise RuntimeError(log.read())
        yield base
    finally:
        process.terminate()
        process.wait(timeout=10)
        log.close()
