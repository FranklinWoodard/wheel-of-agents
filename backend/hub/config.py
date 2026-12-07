"""Load and validate tools.yaml. Anything malformed fails at startup, not mid-request."""
import re
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
ACTION_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")


def _check_path(p: str) -> str:
    if not p.startswith("/") or "://" in p or ".." in p or " " in p:
        raise ValueError(f"bad path {p!r}: must start with / and stay on the tool's host")
    return p


class Auth(BaseModel):
    header: str = Field(pattern=r"^[A-Za-z0-9-]+$")
    env: str = Field(pattern=r"^[A-Z_][A-Z0-9_]*$")


class Action(BaseModel):
    method: str
    path: str


class Tool(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,39}$")
    name: str
    base_url: str
    health: str = "/health"
    auth: Auth | None = None
    panel: str
    enabled: bool = True
    actions: dict[str, Action] = {}

    @field_validator("base_url")
    @classmethod
    def base_url_ok(cls, v: str) -> str:
        if not re.match(r"^https?://[^/\s]+$", v.rstrip("/")):
            raise ValueError("base_url must be scheme://host[:port] with no path")
        return v.rstrip("/")

    @field_validator("health")
    @classmethod
    def health_ok(cls, v: str) -> str:
        return _check_path(v)

    @field_validator("actions", mode="before")
    @classmethod
    def parse_actions(cls, v):
        """Accept the short form `name: METHOD /path`."""
        out = {}
        for name, spec in (v or {}).items():
            if not ACTION_NAME_RE.match(name):
                raise ValueError(f"bad action name {name!r}")
            if not isinstance(spec, str) or len(spec.split()) != 2:
                raise ValueError(f"action {name!r} must look like 'POST /path'")
            method, path = spec.split()
            method = method.upper()
            if method not in METHODS:
                raise ValueError(f"action {name!r}: unknown method {method}")
            out[name] = {"method": method, "path": _check_path(path)}
        return out


class Registry(BaseModel):
    tools: list[Tool]

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [t.id for t in self.tools]
        dupes = {i for i in ids if ids.count(i) > 1}
        if dupes:
            raise ValueError(f"duplicate tool ids: {sorted(dupes)}")
        return self


def load_tools(path: str | Path) -> list[Tool]:
    data = yaml.safe_load(Path(path).read_text()) or {}
    return Registry.model_validate(data).tools
