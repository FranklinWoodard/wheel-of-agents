import pytest
from pydantic import ValidationError

from hub.config import load_tools
from hub.proxy import MissingSecret, UnknownAction, build_request

GOOD = """
tools:
  - id: articles
    name: Article Generator
    base_url: http://127.0.0.1:8001/
    auth: {header: X-Admin-Key, env: BTC_ADMIN_KEY}
    panel: article-review
    actions:
      generate: post /api/articles/generate
      pending: GET /api/articles/pending
  - id: open
    name: No auth
    base_url: http://localhost:9000
    panel: x
"""


def write(tmp_path, text):
    p = tmp_path / "tools.yaml"
    p.write_text(text)
    return p


def test_loads_and_normalizes(tmp_path):
    tools = load_tools(write(tmp_path, GOOD))
    a = tools[0]
    assert a.base_url == "http://127.0.0.1:8001"
    assert a.actions["generate"].method == "POST"
    assert a.health == "/health"
    assert tools[1].auth is None and tools[1].enabled


@pytest.mark.parametrize(
    "bad",
    [
        "generate: POST http://evil.com/x",
        "generate: POST /../admin",
        "generate: FETCH /x",
        "generate: /x",
        "Bad-Name: POST /x",
    ],
)
def test_rejects_bad_actions(tmp_path, bad):
    text = f"""
tools:
  - id: t
    name: t
    base_url: http://127.0.0.1:1
    panel: p
    actions:
      {bad}
"""
    with pytest.raises(ValidationError):
        load_tools(write(tmp_path, text))


def test_rejects_duplicate_ids_and_url_paths(tmp_path):
    dup = "tools:\n" + "  - {id: a, name: a, base_url: 'http://h:1', panel: p}\n" * 2
    with pytest.raises(ValidationError, match="duplicate"):
        load_tools(write(tmp_path, dup))
    with pytest.raises(ValidationError):
        load_tools(write(tmp_path, "tools:\n  - {id: a, name: a, base_url: 'http://h:1/api', panel: p}\n"))


def test_build_request_injects_key(tmp_path):
    tool = load_tools(write(tmp_path, GOOD))[0]
    method, url, headers = build_request(tool, "pending", env={"BTC_ADMIN_KEY": "s3cret"})
    assert (method, url) == ("GET", "http://127.0.0.1:8001/api/articles/pending")
    assert headers == {"X-Admin-Key": "s3cret"}


def test_build_request_errors(tmp_path):
    tool = load_tools(write(tmp_path, GOOD))[0]
    with pytest.raises(UnknownAction):
        build_request(tool, "delete_everything", env={"BTC_ADMIN_KEY": "k"})
    with pytest.raises(MissingSecret) as e:
        build_request(tool, "pending", env={})
    assert e.value.env == "BTC_ADMIN_KEY"


def test_repo_tools_yaml_is_valid():
    from pathlib import Path

    tools = load_tools(Path(__file__).resolve().parents[2] / "tools.yaml")
    assert {t.id for t in tools} >= {"articles", "jobgrind"}
