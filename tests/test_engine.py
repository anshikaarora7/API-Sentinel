import httpx
import pytest
from pydantic import ValidationError
from sentinel.engine import execute, evaluate, validate_target
from sentinel.schemas import TestCase as CaseSpec

def case(**kwargs):
    return CaseSpec(name="Test", url="http://127.0.0.1:8000/demo/health", **kwargs)

@pytest.mark.parametrize("status,expected,passed", [(200,200,True),(404,404,True),(500,200,False),(201,200,False)])
def test_status_assertion(status, expected, passed):
    assert evaluate(case(expected_status=expected), status, 5, {})[0]["passed"] is passed

def test_latency_threshold():
    assert evaluate(case(max_ms=10), 200, 11, {})[1]["passed"] is False

@pytest.mark.parametrize("path,op,value,passed", [
    ("users.0.id","equals",1,True), ("users.0.id","equals",True,False),
    ("users.0.id","exists",None,True), ("users.4.id","exists",None,False),
    ("users.0.name","contains","sh",True), ("users.0.id","contains",1,False),
    ("users.0.missing","equals",None,False)])
def test_json_checks(path,op,value,passed):
    c = case(checks=[{"path":path,"operator":op,"value":value}])
    assert evaluate(c,200,4,{"users":[{"id":1,"name":"Asha"}]})[-1]["passed"] is passed

def test_httpx_execution():
    result = execute(case(checks=[{"path":"ok","value":True}]), httpx.MockTransport(lambda _: httpx.Response(200,json={"ok":True})))
    assert result["passed"] and result["status_code"] == 200 and result["latency_ms"] >= 0

def test_timeout():
    def fail(request):
        raise httpx.ReadTimeout("timed out", request=request)
    result = execute(case(), httpx.MockTransport(fail))
    assert result["passed"] is False and result["error"] == "ReadTimeout"

def test_non_json():
    result = execute(case(checks=[{"path":"status","value":"ok"}]), httpx.MockTransport(lambda _: httpx.Response(200,text="hello")))
    assert not result["passed"]

def test_redirect_not_followed():
    result = execute(case(expected_status=302), httpx.MockTransport(lambda _: httpx.Response(302,headers={"Location":"http://example.com"})))
    assert result["passed"] and result["status_code"] == 302

def test_large_response():
    result = execute(case(), httpx.MockTransport(lambda _: httpx.Response(200,content=b"x"*(1024*1024+1))))
    assert not result["passed"] and "size" in result["error"]

@pytest.mark.parametrize("url", ["https://example.com", "http://127.0.0.1:9001", "file:///tmp/a", "http://user:pass@127.0.0.1:8000", "http://127.0.0.1:8000.evil.test"])
def test_block_target(url):
    with pytest.raises(ValueError):
        validate_target(url)

def test_token_resolution(monkeypatch):
    monkeypatch.setenv("API_TOKEN","test-token")
    def handler(req):
        assert req.headers["Authorization"] == "Bearer test-token"
        return httpx.Response(200)
    assert execute(case(headers={"Authorization":"Bearer ${API_TOKEN}"}), httpx.MockTransport(handler))["passed"]

def test_missing_env(monkeypatch):
    monkeypatch.delenv("API_TOKEN", raising=False)
    result = execute(case(headers={"Authorization":"Bearer ${API_TOKEN}"}), httpx.MockTransport(lambda _: httpx.Response(200)))
    assert not result["passed"] and "Missing environment" in result["error"]

@pytest.mark.parametrize("header", [{"Authorization":"Bearer secret"},{"Host":"evil.com"},{"X-Api-Key":"secret"},{"X-Test":"a\nb"}])
def test_reject_unsafe_header(header):
    with pytest.raises(ValidationError):
        case(headers=header)
