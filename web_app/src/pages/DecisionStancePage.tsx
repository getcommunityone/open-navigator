// #854: every decision with public comment, as one diverging bar each (Against left, For right), sortable, net support
// first. Every figure is the API's own count (`GET /api/decision-stance`, from `decision_public_stance`); nothing is
// estimated. The scope (`?state=`) and the order (`?order=`) live in the URL, so the label, the query and the bars move
// together and survive a refresh.
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import ChartFrame from '../components/chart/ChartFrame'
import DivergingBars from '../components/matrix/DivergingBars'
import api from '../lib/api'
import { STATE_CODES } from '../lib/usStates'
import { withSpan } from '../instrumentation'
import { expandStateName } from '../utils/formatters'
import {
  NO_PUBLIC_COMMENT,
  STANCE_BAR_LEGEND,
  stanceBars,
  type DecisionStanceItem,
} from '../utils/decisionStanceBars'
import NeutralLineNote from '../components/NeutralLineNote'

export type StanceOrder = 'net_support' | 'total'

export interface DecisionStanceResponse {
  available: boolean
  state_code?: string | null
  order: StanceOrder
  total: number
  items: DecisionStanceItem[]
}

export const PAGE_SIZE = 25

const ORDER_LABEL: Record<StanceOrder, string> = {
  net_support: 'Net support',
  total: 'Most speakers',
}

const fmt = (n: number) => n.toLocaleString('en-US')

/** The scope in plain words: "National" or the state's name. */
export function scopeLabel(stateCode: string): string {
  return stateCode ? expandStateName(stateCode) : 'National'
}

/**
 * The takeaway for the bars shown, from their own counts. Without data it falls back to a plain description; it never
 * guesses. Only the decisions on this page are counted, and the title says so.
 */
export function stanceTitle(items: DecisionStanceItem[], scope: string): string {
  const withSpeakers = items.filter((d) => d.speakers_total > 0)
  if (withSpeakers.length === 0) return `Public comment by decision · ${scope}`
  const moreFor = withSpeakers.filter((d) => d.speakers_for > d.speakers_against).length
  const moreAgainst = withSpeakers.filter((d) => d.speakers_against > d.speakers_for).length
  const n = withSpeakers.length
  const on = (k: number) => (n === 1 ? 'this decision' : `${fmt(k)} of these ${fmt(n)} decisions`)
  if (moreAgainst > moreFor) return `More speakers spoke against than for on ${on(moreAgainst)} · ${scope}`
  if (moreFor > moreAgainst) return `More speakers spoke for than against on ${on(moreFor)} · ${scope}`
  if (n === 1) return `As many speakers spoke for as against this decision · ${scope}`
  if (moreFor === 0) return `As many speakers spoke for as against on each of these ${fmt(n)} decisions · ${scope}`
  return `Speakers for and against were each ahead on ${fmt(moreFor)} of these ${fmt(n)} decisions · ${scope}`
}

export function stanceTitleSupport(items: DecisionStanceItem[], total: number): string | null {
  if (items.length === 0) return null
  const sum = (k: keyof DecisionStanceItem) => items.reduce((n, d) => n + Number(d[k] || 0), 0)
  return (
    `${fmt(items.length)} of ${fmt(total)} decisions with public comment shown. ` +
    `Speakers on these: ${fmt(sum('speakers_against'))} against, ${fmt(sum('speakers_for'))} for, ` +
    `${fmt(sum('speakers_question'))} asked a question, ${fmt(sum('speakers_neutral'))} no side. ` +
    'Each speaker is counted once per decision, from the meeting record (decision_public_stance).'
  )
}

export default function DecisionStancePage() {
  const [params, setParams] = useSearchParams()
  const rawState = (params.get('state') || '').trim().toUpperCase()
  const stateCode = STATE_CODES.includes(rawState) ? rawState : ''
  const order: StanceOrder = params.get('order') === 'total' ? 'total' : 'net_support'
  const page = Math.max(0, Number.parseInt(params.get('page') || '0', 10) || 0)
  const scope = scopeLabel(stateCode)

  const { data, isLoading, isError } = useQuery<DecisionStanceResponse>({
    queryKey: ['decision-stance', stateCode, order, page],
    queryFn: () =>
      withSpan(
        'decision_stance.fetch',
        async () => {
          const query: Record<string, string> = { order, limit: String(PAGE_SIZE), offset: String(page * PAGE_SIZE) }
          if (stateCode) query.state = stateCode
          const res = await api.get('/decision-stance', { params: query })
          return res.data as DecisionStanceResponse
        },
        { 'decision_stance.has_state': !!stateCode, 'decision_stance.order': order },
      ),
    placeholderData: keepPreviousData,
  })

  const update = (next: Record<string, string | null>) => {
    const p = new URLSearchParams(params)
    for (const [k, v] of Object.entries(next)) {
      if (v) p.set(k, v)
      else p.delete(k)
    }
    setParams(p)
  }

  const items = data?.items ?? []
  const { rows, maxSide } = stanceBars(items)
  const total = data?.total ?? 0
  const lastPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1)
  // stanceBars orders by net support; for "Most speakers" keep the API's own order.
  const rank = new Map(items.map((d, i) => [d.event_decision_id, i]))
  const ordered = order === 'net_support' ? rows : rows.slice().sort((a, b) => (rank.get(a.id) ?? 0) - (rank.get(b.id) ?? 0))
  // A hand-edited ?page= past the end: say so rather than claim nothing is recorded.
  const pastEnd = items.length === 0 && total > 0

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Public comment by decision</h1>
        <p className="mt-1 text-sm text-gray-600" data-scope-label>
          {scope}
        </p>
        <NeutralLineNote />
      </div>

      <div className="card flex flex-col gap-4 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label htmlFor="stance-state" className="mb-2 block text-sm font-medium text-gray-700">
            Place
          </label>
          <select
            id="stance-state"
            value={stateCode}
            onChange={(e) => update({ state: e.target.value || null, page: null })}
            className="block w-full rounded-md border-gray-300 text-gray-900 shadow-sm"
          >
            <option value="">National</option>
            {STATE_CODES.map((c) => (
              <option key={c} value={c}>
                {expandStateName(c)}
              </option>
            ))}
          </select>
        </div>
        <div className="flex-1" role="group" aria-label="Sort decisions">
          <span className="mb-2 block text-sm font-medium text-gray-700">Sort by</span>
          <div className="flex gap-2">
            {(Object.keys(ORDER_LABEL) as StanceOrder[]).map((o) => (
              <button
                key={o}
                type="button"
                aria-pressed={order === o}
                onClick={() => update({ order: o === 'net_support' ? null : o, page: null })}
                className={`rounded-md border px-3 py-1.5 text-sm ${order === o ? 'border-gray-900 bg-gray-900 text-white' : 'border-gray-300 text-gray-800'}`}
              >
                {ORDER_LABEL[o]}
              </button>
            ))}
          </div>
        </div>
      </div>

      {isLoading ? (
        <p className="text-sm text-gray-600">Loading public comment…</p>
      ) : isError ? (
        <p className="text-sm text-gray-700" role="status">
          Public comment by decision can't be loaded right now.
        </p>
      ) : data && !data.available ? (
        <p className="text-sm text-gray-700" role="status" data-unavailable>
          Public comment by decision isn't published yet.
        </p>
      ) : (
        <ChartFrame
          title={stanceTitle(items, scope)}
          titleAs="h2"
          titleSupport={stanceTitleSupport(items, total)}
          caption={`Each bar is one decision: speakers against to the left, for to the right. Sorted by ${ORDER_LABEL[order].toLowerCase()}.`}
          legend={STANCE_BAR_LEGEND.map((l) => ({ key: l.key, label: l.label, color: l.color }))}
        >
          {pastEnd ? (
            <p className="text-sm text-gray-700" role="status" data-past-end>
              No decisions on this page.{' '}
              <button type="button" className="underline" onClick={() => update({ page: null })}>
                Go to the first page
              </button>
            </p>
          ) : ordered.length > 0 ? (
            <DivergingBars
              rows={ordered}
              maxSide={maxSide}
              revealed
              hot={null}
              axisLabel="Against ← → For"
              hotKeyOf={(s) => s.key}
            />
          ) : (
            <p className="text-sm text-gray-700" role="status" data-empty>
              {NO_PUBLIC_COMMENT} for {scope === 'National' ? 'any decision' : scope}.
            </p>
          )}
        </ChartFrame>
      )}

      {data?.available && total > PAGE_SIZE && !pastEnd && (
        <nav className="flex items-center justify-between text-sm" aria-label="Pages">
          <button type="button" disabled={page <= 0} onClick={() => update({ page: page > 1 ? String(page - 1) : null })}>
            Previous
          </button>
          <span>
            {fmt(page * PAGE_SIZE + 1)}–{fmt(Math.min(total, (page + 1) * PAGE_SIZE))} of {fmt(total)}
          </span>
          <button type="button" disabled={page >= lastPage} onClick={() => update({ page: String(page + 1) })}>
            Next
          </button>
        </nav>
      )}
    </div>
  )
}
