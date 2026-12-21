import RecordActions from '../components/actions/RecordActions'
import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchOrdinance, type OrdinanceAction, type OrdinanceDetailResponse } from '../api/ordinances'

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

/** Plain words for a recorded action. */
const ACTION_WORDS: Record<string, string> = {
  introduced: 'Introduced',
  first_reading: 'First reading',
  second_reading: 'Second reading',
  adopted: 'Adopted',
  failed: 'Failed',
  postponed: 'Postponed',
  referred: 'Referred',
  other: 'Other action',
}

/** "Adopted, 5 to 0" when a tally is recorded; the action alone otherwise. A missing tally is left out, never 0. */
export function actionLabel(a: Pick<OrdinanceAction, 'action' | 'yes_count' | 'no_count'>): string {
  const words = ACTION_WORDS[a.action] ?? a.action.replace(/_/g, ' ')
  return a.yes_count != null && a.no_count != null ? `${words}, ${a.yes_count} to ${a.no_count}` : words
}

/** The meeting page the action came from: our analysed meeting, else the Open Publica meeting. */
export function actionMeetingHref(a: Pick<OrdinanceAction, 'event_meeting_id' | 'meeting_id'>): string | null {
  if (a.event_meeting_id != null) return `/meetings/${a.event_meeting_id}`
  return a.meeting_id ? `/meetings/openpublica/${encodeURIComponent(a.meeting_id)}` : null
}

function safeUrl(url: string | null): string | null {
  return url && /^https?:\/\//i.test(url) ? url : null
}

/** Short, plain-language summary built strictly from the record on file (no invented text). */
function plainSummary(
  ordinance: NonNullable<OrdinanceDetailResponse['ordinance']>,
  status: string | null,
  introduced: string | null,
  finalAction: string | null,
  actions: OrdinanceAction[],
  actionsAvailable: boolean,
): string {
  const kind = ordinance.item_subtype === 'ordinance_amendment' ? 'an amendment to a local ordinance' : 'a local ordinance'
  const place = ordinance.jurisdiction_name ? ` in ${ordinance.jurisdiction_name}` : ''
  const parts: string[] = [`${ordinance.identifier} is ${kind}${place}.`]
  if (status && finalAction) {
    parts.push(`Its recorded status is ${status.toLowerCase()}, with final action on ${finalAction}.`)
  } else if (status) {
    parts.push(`Its recorded status is ${status.toLowerCase()}.`)
  } else if (finalAction) {
    parts.push(`Final action was recorded on ${finalAction}.`)
  }
  if (introduced && introduced !== finalAction) {
    parts.push(`It was introduced on ${introduced}.`)
  }
  if (actionsAvailable && actions.length > 0) {
    const latest = actions[actions.length - 1]
    const latestWhen = formatDate(latest.meeting_date)
    const latestWhat = actionLabel(latest).toLowerCase()
    parts.push(
      latestWhen
        ? `The most recent action on record is ${latestWhat} on ${latestWhen}.`
        : `The most recent action on record is ${latestWhat}.`,
    )
  }
  return parts.join(' ')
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
  const { ordinance, actions, available, actions_available: actionsAvailable = true } = state.data
  if (!available || !ordinance) {
    return <Message title="Ordinance records aren't published yet" body="Check back once they are loaded." />
  }

  const status = statusLabel(ordinance.status, ordinance.status_raw)
  const introduced = formatDate(ordinance.introduced_date)
  const finalAction = formatDate(ordinance.final_action_date)
  const sourceHref = safeUrl(ordinance.source_url)
  const summary = plainSummary(ordinance, status, introduced, finalAction, actions, actionsAvailable)

  return (
    <Shell>
      <article className="bg-white border border-gray-200 rounded-lg p-6">
        <h1 className="text-2xl font-bold text-gray-900">
          {ordinance.identifier}
          {ordinance.title ? `: ${ordinance.title}` : ''}
        </h1>

        {(ordinance.jurisdiction_name || ordinance.item_subtype === 'ordinance_amendment') && (
          <p className="mt-1 text-sm text-gray-600">
            {[ordinance.item_subtype === 'ordinance_amendment' ? 'An amendment to an ordinance' : null, [ordinance.jurisdiction_name, ordinance.state_code].filter(Boolean).join(', ')]
              .filter(Boolean)
              .join(' · ')}
          </p>
        )}

        <section className="mt-5 rounded-lg border border-gray-200 bg-gray-50 p-4" aria-labelledby="ordinance-summary">
          <h2 id="ordinance-summary" className="text-sm font-semibold text-gray-900">
            Summary
          </h2>
          <p className="mt-1 text-sm text-gray-800">{summary}</p>
        </section>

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

        <section className="mt-6" aria-labelledby="ordinance-text">
          <h2 id="ordinance-text" className="text-lg font-semibold text-gray-900 mb-2">
            Full text
          </h2>
          <p className="text-sm text-gray-600">We don't hold the text of this ordinance yet. Use the source link at the bottom of this page to see the meeting record.</p>
        </section>

        <section className="mt-6" aria-labelledby="ordinance-actions">
          <h2 id="ordinance-actions" className="text-lg font-semibold text-gray-900 mb-2">
            What happened
          </h2>
          {!actionsAvailable ? (
            <p className="text-sm text-gray-600">The record of what happened to it isn&apos;t published yet.</p>
          ) : actions.length === 0 ? (
            <p className="text-sm text-gray-600">No actions on record.</p>
          ) : (
            <ol className="space-y-3">
              {actions.map((a) => {
                const when = formatDate(a.meeting_date)
                const href = actionMeetingHref(a)
                return (
                  <li key={a.local_legislation_action_id} className="border border-gray-200 rounded p-3 text-sm">
                    <div className="font-medium text-gray-900">{actionLabel(a)}</div>
                    {when && <div className="text-gray-500">{when}</div>}
                    {a.action_text && <p className="mt-1 text-gray-800">“{a.action_text}”</p>}
                    {href && (
                      <Link to={href} className="text-blue-600 hover:underline">
                        Open the meeting
                      </Link>
                    )}
                  </li>
                )
              })}
            </ol>
          )}
        </section>

        {/* #4252 */}
        <RecordActions kind="ordinance" placeName={ordinance.jurisdiction_name} stateCode={ordinance.state_code} />

        {sourceHref && (
          <section className="mt-6 border-t border-gray-200 pt-4 text-sm" aria-labelledby="ordinance-source">
            <h2 id="ordinance-source" className="text-sm font-semibold text-gray-900">
              Source
            </h2>
            <p className="mt-1">
              <a href={sourceHref} target="_blank" rel="noopener noreferrer" className="text-blue-600 hover:underline">
                View the meeting record
              </a>
            </p>
          </section>
        )}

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
  // The route keeps its :ordinanceUid name; the value is now the item's local_legislation_id (#237).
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
