import { useEffect, useState } from 'react'
import { listTools, toolHealth } from './api.js'
import { panels } from './panels/index.js'

const HEALTH_EVERY_MS = 15000

export default function App() {
  const [tools, setTools] = useState([])
  const [health, setHealth] = useState({})
  const [active, setActive] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    listTools()
      .then((ts) => {
        setTools(ts)
        setActive((a) => a ?? ts[0]?.id ?? null)
      })
      .catch((e) => setError(`Hub backend unreachable: ${e.message}`))
  }, [])

  useEffect(() => {
    if (!tools.length) return
    const check = () =>
      tools.forEach((t) =>
        toolHealth(t.id)
          .then((h) => setHealth((prev) => ({ ...prev, [t.id]: h })))
          .catch(() => setHealth((prev) => ({ ...prev, [t.id]: { up: false } }))),
      )
    check()
    const timer = setInterval(check, HEALTH_EVERY_MS)
    return () => clearInterval(timer)
  }, [tools])

  const tool = tools.find((t) => t.id === active)
  const Panel = tool ? panels[tool.panel] : null

  return (
    <div className="shell">
      <aside className="wheel">
        <h1 className="brand">Wheel of Agents</h1>
        <nav>
          {tools.map((t) => {
            const h = health[t.id]
            const state = h === undefined ? 'unknown' : h.up ? 'up' : 'down'
            return (
              <button
                key={t.id}
                className={`problem ${t.id === active ? 'active' : ''}`}
                onClick={() => setActive(t.id)}
              >
                <span className={`dot ${state}`} title={state} />
                {t.name}
              </button>
            )
          })}
        </nav>
      </aside>
      <main className="stage">
        {error && <p className="error">{error}</p>}
        {!error && !tool && <p className="muted">No tools enabled in tools.yaml.</p>}
        {tool && !Panel && <p className="muted">No panel named “{tool.panel}” yet.</p>}
        {tool && Panel && <Panel tool={tool} up={health[tool.id]?.up} />}
      </main>
    </div>
  )
}
