"""Wheel of Agents hub API.

GET  /api/tools                              enabled tools from tools.yaml
GET  /api/tools/{id}/health                  is the tool's service up?
POST /api/tools/{id}/actions/{action}        run an allowlisted action (needs header X-Hub: 1)
"""
import os
import time
from pathlib import Path

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from .config import Tool, load_tools
from .proxy import MissingSecret, UnknownAction, build_request

ROOT = Path(__file__).resolve().parents[2]

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass

HEALTH_TIMEOUT = 3.0
ACTION_TIMEOUT = 180.0  # article generation runs an LLM, an LLM critic and source checks


def create_app(tools_path: str | Path | None = None, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    tools_path = tools_path or os.environ.get("WOA_TOOLS", ROOT / "tools.yaml")
    tools: dict[str, Tool] = {t.id: t for t in load_tools(tools_path) if t.enabled}
    app = FastAPI(title="Wheel of Agents")

    def client(timeout: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=timeout, transport=transport)

    def get_tool(tool_id: str) -> Tool:
        tool = tools.get(tool_id)
        if tool is None:
            raise HTTPException(404, "unknown or disabled tool")
        return tool

    @app.get("/api/tools")
    def list_tools():
        return [
            {"id": t.id, "name": t.name, "panel": t.panel, "actions": sorted(t.actions)}
            for t in tools.values()
        ]

    @app.get("/api/tools/{tool_id}/health")
    async def tool_health(tool_id: str):
        tool = get_tool(tool_id)
        start = time.perf_counter()
        try:
            async with client(HEALTH_TIMEOUT) as c:
                r = await c.get(tool.base_url + tool.health)
        except httpx.HTTPError:
            return {"up": False, "status": None, "ms": None}
        return {"up": r.is_success, "status": r.status_code, "ms": round((time.perf_counter() - start) * 1000)}

    @app.post("/api/tools/{tool_id}/actions/{action}")
    async def run_action(tool_id: str, action: str, request: Request, x_hub: str | None = Header(default=None)):
        # A custom header forces a CORS preflight, which this app never approves,
        # so other websites open in your browser can't fire actions at localhost.
        if x_hub != "1":
            raise HTTPException(403, "missing X-Hub header")
        tool = get_tool(tool_id)
        try:
            method, url, headers = build_request(tool, action)
        except UnknownAction:
            raise HTTPException(404, f"{tool_id} has no action {action!r}")
        except MissingSecret as e:
            raise HTTPException(500, f"set {e.env} in .env and restart the hub")

        raw = await request.body()
        try:
            body = await request.json() if raw else None
        except ValueError:
            raise HTTPException(400, "body must be JSON")

        try:
            async with client(ACTION_TIMEOUT) as c:
                r = await c.request(
                    method,
                    url,
                    headers=headers,
                    params=dict(request.query_params),
                    json=body if method != "GET" else None,
                )
        except httpx.TimeoutException:
            raise HTTPException(504, f"{tool.name} timed out")
        except httpx.HTTPError:
            raise HTTPException(502, f"{tool.name} is unreachable at {tool.base_url}")

        try:
            data = r.json()
        except ValueError:
            data = {"detail": r.text[:500]}
        return JSONResponse(data, status_code=r.status_code)

    return app
