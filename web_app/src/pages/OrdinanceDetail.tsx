import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchOrdinance, type OrdinanceDetailResponse } from '../api/ordinances'

/** Plain words for the shared status vocabulary. */
const STATUS_WORDS: Record<string, string> = {
  introduced: 'Introduced',
  pending: 'Pending',
  passed: 'Passed',
  enacted: 'Enacted',
  failed: 'Failed',
  vetoed: 'Vetoed',
}

/** The status in plain words, or the source's own wording (labelled) when we hold no mapped status. */
export function statusLabel(status: string | null, statusRaw: string | null): string | null {
  if (status && STATUS_WORDS[status]) return STATUS_WORDS[status]
  if (statusRaw) return `${statusRaw} (the source's wording)`
  return null
}

/** "March 4, 2026" from an ISO date; the input itself if it doesn't parse. */
export function formatDate(iso: string | null): string | null {
  if (!iso) return null
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso)
  if (!m) return iso
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])))
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' })
}

function safeUrl(url: string | null): string | null {
  return url && /^https?:\/\//i.test(url) ? url : null
}

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen page-bg py-8">
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">{children}</div>
    </div>
  )
}

function Message({ title, body, tone = 'neutral' }: { title: string; body?: string; tone?: 'neutral' | 'error' }) {
  const box = tone === 'error' ? 'bg-red-50 border-red-200 text-red-900' : 'bg-white border-gray-200 text-gray-900'
  return (
    <Shell>
      <div className={`border rounded-lg p-8 text-center ${box}`} role={tone === 'error' ? 'alert' : undefined}>
        <h1 className="text-lg font-semibold mb-2">{title}</h1>
        {body && <p className="text-sm">{body}</p>}
      </div>
    </Shell>
  )
}

export type OrdinanceViewState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'not_found' }
  | { kind: 'data'; data: OrdinanceDetailResponse }

export function OrdinanceDetailView({ state }: { state: OrdinanceViewState }) {
  if (state.kind === 'loading') {
    return (
      <Shell>
        <p className="text-gray-600 text-center py-24">Loading ordinance...</p>
      </Shell>
    )
  }
  if (state.kind === 'error') {
    return <Message tone="error" title="We couldn't load this ordinance right now." body="Please try again in a moment." />
  }
  if (state.kind === 'not_found') {
    return <Message title="Ordinance not found" body="We have no ordinance with that address." />
  }
  const { ordinance, amendments, available } = state.data
  if (!available || !ordinance) {
    return <Message title="Ordinance records aren't published yet" body="Check back once they are loaded." />
  }

  const status = statusLabel(ordinance.status, ordinance.status_raw)
  const introduced = formatDate(ordinance.introduced_date)
  const finalAction = formatDate(ordinance.final_action_date)
  const sourceHref = safeUrl(ordinance.source_url)

  return (
    <Shell>
      <article className="bg-white border border-gray-200 rounded-lg p-6">
        <h1 className="text-2xl font-bold text-gray-900">
          {ordinance.identifier}
          {ordinance.title ? `: ${ordinance.title}` : ''}
        </h1>

        <dl className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
          <div>
            <dt className="text-gray-500">Status</dt>
            <dd className="text-gray-900">{status ?? 'Not reported'}</dd>
          </div>
          <div>
            <dt className="text-gray-500">Introduced</dt>
            <dd className="text-gray-900">{introduced ?? 'Not reported'}</dd>
          </div>
          <div>
            <dt className="text-gray-500">Final action</dt>
            <dd className="text-gray-900">{finalAction ?? 'Not reported'}</dd>
          </div>
        </dl>

        {sourceHref && (
          <p className="mt-4 text-sm">
            <a href={sourceHref} target="_blank" rel="noopener noreferrer" className="text-blue-600 hover:underline">
              View the source document
            </a>
          </p>
        )}

        <section className="mt-6" aria-labelledby="ordinance-text">
          <h2 id="ordinance-text" className="text-lg font-semibold text-gray-900 mb-2">
            Full text
          </h2>
          {ordinance.full_text ? (
            <pre className="whitespace-pre-wrap break-words text-sm text-gray-800 bg-gray-50 border border-gray-200 rounded p-4 font-sans leading-relaxed">
              {ordinance.full_text}
            </pre>
          ) : (
            <p className="text-sm text-gray-600">The text of this ordinance isn't available. See the source document.</p>
          )}
        </section>

        <section className="mt-6" aria-labelledby="ordinance-amendments">
          <h2 id="ordinance-amendments" className="text-lg font-semibold text-gray-900 mb-2">
            Amendments
          </h2>
          {amendments.length === 0 ? (
            <p className="text-sm text-gray-600">No amendments on file.</p>
          ) : (
            <ul className="space-y-3">
              {amendments.map((a) => {
                const href = safeUrl(a.source_url)
                const when = formatDate(a.amended_date)
                return (
                  <li key={a.amendment_uid} className="border border-gray-200 rounded p-3 text-sm">
                    <div className="font-medium text-gray-900">{a.identifier ?? 'Amendment'}</div>
                    {when && <div className="text-gray-500">{when}</div>}
                    {a.description && <p className="mt-1 text-gray-800">{a.description}</p>}
                    {href && (
                      <a href={href} target="_blank" rel="noopener noreferrer" className="text-blue-600 hover:underline">
                        Source for this amendment
                      </a>
                    )}
                  </li>
                )
              })}
            </ul>
          )}
        </section>

        <p className="mt-6 text-sm">
          <Link to="/" className="text-blue-600 hover:underline">
            Back to home
          </Link>
        </p>
      </article>
    </Shell>
  )
}

export default function OrdinanceDetail() {
  const { ordinanceUid = '' } = useParams<{ ordinanceUid: string }>()
  const q = useQuery({
    queryKey: ['ordinance', ordinanceUid],
    queryFn: () => fetchOrdinance(ordinanceUid),
    enabled: ordinanceUid !== '',
    retry: false,
  })

  let state: OrdinanceViewState
  if (q.isError) state = { kind: 'error' }
  else if (q.data === null) state = { kind: 'not_found' }
  else if (q.data === undefined) state = { kind: 'loading' }
  else state = { kind: 'data', data: q.data }
  return <OrdinanceDetailView state={state} />
}
