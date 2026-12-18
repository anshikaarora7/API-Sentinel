from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator
import re

class CheckSpec(BaseModel):
    path: str = Field(min_length=1, max_length=120, description="JSON field path, e.g. users.0.id")
    operator: Literal["exists", "equals", "contains"] = "equals"
    value: Any = None

class TestCase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    suite: str = Field(default="Default", min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9 _.-]*$")
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"] = "GET"
    url: str = Field(min_length=1, max_length=2048)
    headers: dict[str, str] = Field(default_factory=dict)
    body: Any = None
    expected_status: int = Field(default=200, ge=100, le=599)
    max_ms: int = Field(default=1500, ge=1, le=30000)
    checks: list[CheckSpec] = Field(default_factory=list, max_length=25)

    @field_validator("headers")
    @classmethod
    def validate_headers(cls, value):
        for key, val in value.items():
            if not re.fullmatch(r"[A-Za-z0-9-]+", key) or "\r" in val or "\n" in val:
                raise ValueError("Invalid HTTP header")
            low = key.lower()
            if low in {"host", "content-length", "transfer-encoding", "connection", "proxy-authorization", "cookie"}:
                raise ValueError(f"Header {key} is not supported")
            if any(s in low for s in ("authorization", "token", "key", "secret")) and not re.fullmatch(r"(?:Bearer )?\$\{[A-Z_][A-Z0-9_]*\}", val):
                raise ValueError("Sensitive headers must reference an environment variable, e.g. Bearer ${API_TOKEN}")
        return value
