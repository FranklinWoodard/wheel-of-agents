// The browser only ever talks to the hub backend (proxied at /api).

async function parse(r) {
  const data = await r.json().catch(() => ({}))
  if (!r.ok) {
    const d = data.detail
    throw new Error(typeof d === 'string' ? d : d ? JSON.stringify(d) : `HTTP ${r.status}`)
  }
  return data
}

export const listTools = () => fetch('/api/tools').then(parse)

export const toolHealth = (id) => fetch(`/api/tools/${id}/health`).then(parse)

// Every action is a POST to the hub; the hub uses the method from tools.yaml.
export const act = (id, action, body) =>
  fetch(`/api/tools/${id}/actions/${action}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Hub': '1' },
    body: JSON.stringify(body ?? {}),
  }).then(parse)
