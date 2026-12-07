import json

import pytest

pytest.importorskip("fastapi")
httpx = pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from hub.main import create_app  # noqa: E402

TOOLS = """
tools:
  - id: articles
    name: Article Generator
    base_url: http://tool.test
    auth: {header: X-Admin-Key, env: BTC_ADMIN_KEY}
    panel: article-review
    actions:
      generate: POST /api/articles/generate
      pending: GET /api/articles/pending
  - id: disabled
    name: Disabled
    base_url: http://disabled.test
    panel: x
    enabled: false
"""
HUB = {"X-Hub": "1"}


@pytest.fixture
def seen():
    return []


@pytest.fixture
def client(tmp_path, monkeypatch, seen):
    monkeypatch.setenv("BTC_ADMIN_KEY", "s3cret")
    p = tmp_path / "tools.yaml"
    p.write_text(TOOLS)

    def handler(req: httpx.Request):
        seen.append(req)
        if req.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if req.url.path == "/api/articles/pending":
            return httpx.Response(200, json=[{"draft_id": "abc"}])
        if req.url.path == "/api/articles/generate":
            body = json.loads(req.content)
            if not body.get("prompt"):
                return httpx.Response(400, json={"detail": "prompt required"})
            return httpx.Response(200, json={"draft_id": "new", "eval_errors": []})
        return httpx.Response(404)

    return TestClient(create_app(p, transport=httpx.MockTransport(handler)))


def test_lists_only_enabled_tools(client):
    r = client.get("/api/tools")
    assert [t["id"] for t in r.json()] == ["articles"]
    assert r.json()[0]["actions"] == ["generate", "pending"]


def test_health(client):
    assert client.get("/api/tools/articles/health").json()["up"] is True
    assert client.get("/api/tools/disabled/health").status_code == 404


def test_action_forwards_key_and_body(client, seen):
    r = client.post("/api/tools/articles/actions/generate", json={"prompt": "difficulty"}, headers=HUB)
    assert r.status_code == 200 and r.json()["draft_id"] == "new"
    assert seen[-1].headers["X-Admin-Key"] == "s3cret"
    assert seen[-1].method == "POST"


def test_get_action_sends_no_body(client, seen):
    r = client.post("/api/tools/articles/actions/pending", headers=HUB)
    assert r.json() == [{"draft_id": "abc"}]
    assert seen[-1].method == "GET" and seen[-1].content == b""


def test_upstream_errors_pass_through(client):
    r = client.post("/api/tools/articles/actions/generate", json={}, headers=HUB)
    assert r.status_code == 400 and r.json()["detail"] == "prompt required"


def test_requires_hub_header(client, seen):
    r = client.post("/api/tools/articles/actions/pending")
    assert r.status_code == 403 and seen == []


def test_unknown_action_and_missing_secret(client, monkeypatch):
    assert client.post("/api/tools/articles/actions/nuke", headers=HUB).status_code == 404
    monkeypatch.delenv("BTC_ADMIN_KEY")
    r = client.post("/api/tools/articles/actions/pending", headers=HUB)
    assert r.status_code == 500 and "BTC_ADMIN_KEY" in r.json()["detail"]
