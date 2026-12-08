import { useCallback, useEffect, useState } from 'react'
import { act } from '../api.js'

// Generate → review checks and critic → approve / override / reject.
// Talks to bitcoin-dashboard's /api/articles/* through the hub.

export default function ArticleReview({ tool, up }) {
  const [prompt, setPrompt] = useState('')
  const [drafts, setDrafts] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [busy, setBusy] = useState(null) // 'generate' | 'approve' | 'override' | 'reject' | null
  const [message, setMessage] = useState(null)
  const [confirmOverride, setConfirmOverride] = useState(false)

  const run = (action, body) => act(tool.id, action, body)

  const refresh = useCallback(async () => {
    try {
      const list = await act(tool.id, 'pending')
      list.sort((a, b) => (b.created ?? 0) - (a.created ?? 0))
      setDrafts(list)
    } catch (e) {
      setMessage({ kind: 'error', text: e.message })
    }
  }, [tool.id])

  useEffect(() => {
    if (up) refresh()
  }, [up, refresh])

  const selected = drafts.find((d) => d.draft_id === selectedId)

  async function generate(e) {
    e.preventDefault()
    if (!prompt.trim()) return
    setBusy('generate')
    setMessage({ kind: 'info', text: 'Drafting, checking sources and running the critic. This can take a minute.' })
    try {
      const d = await run('generate', { prompt: prompt.trim() })
      setPrompt('')
      await refresh()
      setSelectedId(d.draft_id)
      setMessage({ kind: d.ready_for_approval ? 'ok' : 'warn', text: d.ready_for_approval ? 'Draft passed all checks.' : 'Draft has issues. Review before approving.' })
    } catch (err) {
      setMessage({ kind: 'error', text: err.message })
    } finally {
      setBusy(null)
    }
  }

  async function decide(kind) {
    if (!selected) return
    setBusy(kind)
    try {
      if (kind === 'reject') {
        await run('reject', { draft_id: selected.draft_id })
        setMessage({ kind: 'ok', text: 'Draft rejected.' })
      } else {
        const r = await run('approve', { draft_id: selected.draft_id, override: kind === 'override' })
        setMessage({ kind: 'ok', text: `Published: /articles/${r.article?.slug ?? ''}` })
      }
      setSelectedId(null)
      await refresh()
    } catch (err) {
      setMessage({ kind: 'error', text: err.message })
    } finally {
      setBusy(null)
      setConfirmOverride(false)
    }
  }

  if (up === false) {
    return (
      <section>
        <h2>{tool.name}</h2>
        <p className="error">Offline: the hub can't reach this tool. Check that its backend is running and that its address in tools.yaml is right.</p>
      </section>
    )
  }

  return (
    <section className="articles">
      <h2>{tool.name}</h2>

      <form className="card generate" onSubmit={generate}>
        <label htmlFor="prompt" className="label">New article</label>
        <textarea
          id="prompt"
          rows={3}
          placeholder="e.g. How the difficulty adjustment works"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          disabled={busy === 'generate'}
        />
        <button type="submit" disabled={!prompt.trim() || busy !== null}>
          {busy === 'generate' ? 'Generating…' : 'Generate draft'}
        </button>
      </form>

      {message && <p className={`msg ${message.kind}`}>{message.text}</p>}

      <div className="split">
        <div className="card list">
          <div className="row">
            <span className="label">Pending ({drafts.length})</span>
            <button className="ghost" onClick={refresh} disabled={busy !== null}>Refresh</button>
          </div>
          {drafts.length === 0 && <p className="muted">No drafts waiting.</p>}
          {drafts.map((d) => {
            const errors = d.eval_errors?.length ?? 0
            const pass = errors === 0 && d.critic?.pass === true
            return (
              <button
                key={d.draft_id}
                className={`draft ${d.draft_id === selectedId ? 'active' : ''}`}
                onClick={() => { setSelectedId(d.draft_id); setConfirmOverride(false) }}
              >
                <span className="title">{d.article?.title ?? '(untitled)'}</span>
                <span className={`badge ${pass ? 'pass' : 'fail'}`}>
                  {pass ? 'ready' : `${errors} issue${errors === 1 ? '' : 's'} · critic ${d.critic?.score ?? '?'}/5`}
                </span>
              </button>
            )
          })}
        </div>

        <div className="card detail">
          {!selected && <p className="muted">Select a draft to review.</p>}
          {selected && <DraftDetail d={selected} />}
          {selected && (
            <div className="actions">
              <button onClick={() => decide('approve')} disabled={busy !== null}>
                {busy === 'approve' ? 'Approving…' : 'Approve'}
              </button>
              {!confirmOverride ? (
                <button className="ghost" onClick={() => setConfirmOverride(true)} disabled={busy !== null}>
                  Approve with override
                </button>
              ) : (
                <button className="warn" onClick={() => decide('override')} disabled={busy !== null}>
                  Confirm override (skips content rules, recorded on the article)
                </button>
              )}
              <button className="danger" onClick={() => decide('reject')} disabled={busy !== null}>
                Reject
              </button>
            </div>
          )}
        </div>
      </div>
    </section>
  )
}

function DraftDetail({ d }) {
  const a = d.article ?? {}
  return (
    <article>
      <p className="label">{a.category} · draft {d.draft_id}</p>
      <h3 className="serif">{a.title}</h3>
      {a.summary && <p className="summary">{a.summary}</p>}

      {(d.eval_errors?.length > 0 || d.critic?.problems?.length > 0) && (
        <div className="issues">
          {d.eval_errors?.map((e, i) => <p key={`e${i}`} className="issue">Check: {e}</p>)}
          {d.critic?.problems?.map((p, i) => <p key={`c${i}`} className="issue">Critic: {p}</p>)}
        </div>
      )}

      <div className="prose">{a.body}</div>

      {a.why_it_mattered && (
        <>
          <p className="label">Why it mattered</p>
          <div className="prose">{a.why_it_mattered}</div>
        </>
      )}

      {a.sources?.length > 0 && (
        <>
          <p className="label">Sources</p>
          <ul className="sources">
            {a.sources.map((s, i) => (
              <li key={i}><a href={s.url} target="_blank" rel="noreferrer">{s.title}</a></li>
            ))}
          </ul>
        </>
      )}
    </article>
  )
}
