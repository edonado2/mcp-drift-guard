import { useEffect, useState } from 'react'

type Change = {
  kind: string
  severity: string
  tool: string
  path: string
  detail: string
}

type DiffArtifact = {
  run_id: string
  created_at: string
  server_command: string[]
  baseline_digest: string
  candidate_digest: string
  changes: Change[]
  exit_code: number
}

type Status = 'loading' | 'ready' | 'error'

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isChange(value: unknown): value is Change {
  return (
    isRecord(value) &&
    typeof value.kind === 'string' &&
    typeof value.severity === 'string' &&
    typeof value.tool === 'string' &&
    typeof value.path === 'string' &&
    typeof value.detail === 'string'
  )
}

function isDiffArtifact(value: unknown): value is DiffArtifact {
  return (
    isRecord(value) &&
    typeof value.run_id === 'string' &&
    Array.isArray(value.changes) &&
    value.changes.every(isChange)
  )
}

export default function App() {
  const [runs, setRuns] = useState<DiffArtifact[]>([])
  const [status, setStatus] = useState<Status>('loading')
  const [error, setError] = useState('')
  const [expanded, setExpanded] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/diffs', { signal: controller.signal })
      .then((response) => {
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`)
        }
        return response.json() as Promise<{ items: unknown }>
      })
      .then((data) => {
        if (!Array.isArray(data.items) || !data.items.every(isDiffArtifact)) {
          throw new Error('Invalid diff response')
        }
        setRuns(data.items)
        setStatus('ready')
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) {
          return
        }
        setError(cause instanceof Error ? cause.message : 'Unknown error')
        setStatus('error')
      })
    return () => controller.abort()
  }, [])

  return (
    <main>
      <h1>MCP contract diffs</h1>

      {status === 'loading' && <p role="status">Loading diffs…</p>}
      {status === 'error' && (
        <p role="alert">Could not load diffs: {error}</p>
      )}
      {status === 'ready' && runs.length === 0 && <p>No diff artifacts yet.</p>}

      {status === 'ready' && runs.length > 0 && (
        <ul className="runs">
          {runs.map((run) => {
            const isExpanded = expanded === run.run_id
            const detailsId = `changes-${run.run_id}`
            return (
              <li className="run" key={run.run_id}>
                <div className="run-summary">
                  <div>
                    <h2>{run.run_id}</h2>
                    <dl className="digests">
                      <div>
                        <dt>Baseline</dt>
                        <dd>
                          <code>{run.baseline_digest}</code>
                        </dd>
                      </div>
                      <div>
                        <dt>Candidate</dt>
                        <dd>
                          <code>{run.candidate_digest}</code>
                        </dd>
                      </div>
                    </dl>
                  </div>
                  <div className="run-actions">
                    <span
                      className={`exit-code ${run.exit_code === 0 ? 'exit-code--ok' : 'exit-code--nonzero'}`}
                    >
                      Exit code {run.exit_code}
                    </span>
                    <button
                      type="button"
                      aria-expanded={isExpanded}
                      aria-controls={detailsId}
                      aria-label={`${isExpanded ? 'Hide' : 'Show'} changes for ${run.run_id}`}
                      onClick={() =>
                        setExpanded(isExpanded ? null : run.run_id)
                      }
                    >
                      {isExpanded ? 'Hide changes' : 'Show changes'}
                    </button>
                  </div>
                </div>

                <div id={detailsId} className="changes" hidden={!isExpanded}>
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">Severity</th>
                        <th scope="col">Kind</th>
                        <th scope="col">Tool</th>
                        <th scope="col">Path</th>
                        <th scope="col">Detail</th>
                      </tr>
                    </thead>
                    <tbody>
                      {run.changes.length === 0 ? (
                        <tr>
                          <td colSpan={5}>No changes.</td>
                        </tr>
                      ) : (
                        run.changes.map((change, index) => (
                          <tr
                            key={`${change.kind}-${change.tool}-${change.path}-${index}`}
                          >
                            <td>
                              <span
                                className={`badge badge--${change.severity}`}
                              >
                                {change.severity}
                              </span>
                            </td>
                            <td>{change.kind}</td>
                            <td>{change.tool}</td>
                            <td>
                              <code>{change.path}</code>
                            </td>
                            <td>{change.detail}</td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </main>
  )
}
