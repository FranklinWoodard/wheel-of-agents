# Wheel of Agents

A local hub for my agent tools. Each tool is a problem on the wheel: its own small service with an
HTTP API. The hub lists them, shows whether they're up, and gives each one a panel.

First problem: the **Article Generator** from [bitcoin-dashboard](https://github.com/FranklinWoodard/bitcoin-dashboard).
Generate a draft, read the eval errors and critic notes, then approve, override or reject in the UI
instead of curl.

```
browser ──▶ hub frontend (:5174) ──▶ hub backend (:8765) ──▶ tool services
                                       reads tools.yaml        articles  :8001
                                       holds the keys          articles-live  api.franklinwoodard.com
                                                               jobgrind  :8000 (off for now)
```

## Run it

```bash
# 1. The tool: bitcoin-dashboard backend on 8001
cd ../bitcoin-dashboard/backend && uvicorn main:app --port 8001

# 2. Hub backend
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp ../.env.example ../.env          # set BTC_ADMIN_KEY = bitcoin-dashboard's ADMIN_KEY
uvicorn hub.main:create_app --factory --port 8765 --reload

# 3. Hub frontend
cd frontend && npm install && npm run dev   # http://127.0.0.1:5174 (fails if 5174 is taken)
```

Tests: `cd backend && pytest` (offline; tool services are faked).

## Adding a tool

1. Give it an HTTP API on its own port.
2. Add an entry to `tools.yaml`: `base_url`, `health`, `auth` (header + env var name), `panel`, and
   the `actions` the hub may call (`name: METHOD /path`).
3. Put its key in `.env`.
4. Write `frontend/src/panels/YourPanel.jsx` and register it in `panels/index.js`.

## Rules

- The browser only talks to the hub. Keys stay in `.env` and are added server-side.
- Only actions listed in `tools.yaml` can be called. Paths are checked to stay on the tool's host.
- Action calls need an `X-Hub: 1` header. Custom headers force a CORS preflight the hub never
  approves, so other sites in your browser can't trigger actions on localhost.
- Everything binds to 127.0.0.1.
- Least privilege for production: `articles-live` holds the backend's **drafts** key, which can
  generate, list and reject but not publish (approve returns 403). Publishing to the live site is a
  manual step with the publish key from the password manager (bitcoin-dashboard `docs/deploy.md`).
  A leaked `.env` can spend LLM credits, but it can't put anything on franklinwoodard.com.

## Roadmap

- [x] Hub shell: registry, health, action proxy
- [x] Article review panel
- [ ] Cross-model critic: Grok drafts, Claude critiques, one revision, human approves
- [ ] jobgrind panel
