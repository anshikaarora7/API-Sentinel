import csv
import io
import httpx

def test_end_to_end(live_api):
    with httpx.Client(base_url=live_api, timeout=30, trust_env=False) as c:
        assert c.get("/health").json()["status"] == "ok"
        assert c.post("/seed").json()["created"] == 6
        assert c.post("/seed").json()["created"] == 0
        tests = c.get("/cases").json()
        assert len(tests) == 6
        runs = c.post("/suites/Demo%20regression/run").json()
        assert len(runs) == 6 and all(r["passed"] for r in runs)
        spec = {"name":"=Formula test","suite":"Negative","url":live_api+"/demo/health","expected_status":500}
        created = c.post("/cases",json=spec)
        assert created.status_code == 201
        case_id = created.json()["id"]
        failed = c.post(f"/cases/{case_id}/run").json()
        assert not failed["passed"]
        assert c.put(f"/cases/{case_id}",json=spec|{"expected_status":200}).status_code == 200
        assert c.post(f"/cases/{case_id}/run").json()["passed"]
        assert c.delete(f"/cases/{case_id}").status_code == 204
        assert c.post(f"/cases/{case_id}/run").status_code == 404
        assert len(c.get("/runs", params={"suite":"Negative"}).json()) == 2
        assert len(c.get("/reports/json").json()) == 8
        rows = list(csv.DictReader(io.StringIO(c.get("/reports/csv",params={"suite":"Negative"}).text)))
        assert len(rows) == 2 and rows[0]["name"] == "'=Formula test"
        assert c.get("/reports/xml").status_code == 400
        assert c.post("/suites/Unknown/run").status_code == 404
        assert c.post("/cases",json=spec|{"url":"https://example.com"}).status_code == 422

def test_authenticated_demo(live_api):
    with httpx.Client(base_url=live_api, timeout=30, trust_env=False) as c:
        spec = {"name":"Authorized request","suite":"Auth","url":live_api+"/demo/protected",
                "headers":{"Authorization":"Bearer ${DEMO_API_TOKEN}"},"checks":[{"path":"authorized","value":True}]}
        result = c.post("/cases",json=spec)
        assert result.status_code == 201
        run = c.post(f"/cases/{result.json()['id']}/run").json()
        assert run["passed"] and "demo-token" not in str(run)

def test_monitor_command(live_api, monkeypatch):
    import subprocess
    import sys
    monkeypatch.setenv("SENTINEL_API_URL", live_api)
    with httpx.Client(base_url=live_api, timeout=30, trust_env=False) as c:
        c.post("/seed")
        # A separate named suite with a deterministic failed assertion.
        c.post("/cases",json={"name":"Wrong expected status","suite":"Monitor failure","url":live_api+"/demo/health","expected_status":500})
    passed = subprocess.run([sys.executable,"-m","sentinel.monitor","--suite","Demo regression"], capture_output=True,text=True,timeout=30)
    failed = subprocess.run([sys.executable,"-m","sentinel.monitor","--suite","Monitor failure"], capture_output=True,text=True,timeout=30)
    assert passed.returncode == 0 and "6/6 passed" in passed.stdout
    assert failed.returncode == 1 and "0/1 passed" in failed.stdout
