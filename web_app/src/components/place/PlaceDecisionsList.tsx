// Every decided item from Pass 2 meeting reads for a place (#3354).
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  fetchPlaceDecisions,
  type PlaceDecisionFilter,
  type PlaceDecisionItem,
} from '../../api/placeDecisions'
import { NEUTRAL_LINE } from '../../utils/neutralLine'

const CLOSE_RESULTS = new Set(['failed', 'tabled', 'continued', 'withdrawn'])

export function formatDecisionDate(iso: string | null | undefined): string | null {
  if (!iso) return null
  const d = new Date(`${iso}T00:00:00`)
  return Number.isNaN(d.getTime())
    ? null
    : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

export function formatDecisionAmount(amount: number | null | undefined): string | null {
  if (amount == null || !Number.isFinite(amount) || amount <= 0) return null
  if (amount >= 1_000_000_000) {
    return `$${(amount / 1_000_000_000).toFixed(amount % 1_000_000_000 === 0 ? 0 : 1)} billion`
  }
  if (amount >= 1_000_000) {
    return `$${(amount / 1_000_000).toFixed(amount % 1_000_000 === 0 ? 0 : 1)} million`
  }
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: amount % 1 === 0 ? 0 : 2,
  }).format(amount)
}

export function formatDecisionVoteLabel(item: PlaceDecisionItem): string {
  const result = (item.result ?? '').trim().toLowerCase()
  const label = result ? result.replace('_', ' ') : 'Recorded'
  const pretty = label.charAt(0).toUpperCase() + label.slice(1)
  if (item.ayes != null && item.nays != null) {
    return `${pretty} ${item.ayes}–${item.nays}`
  }
  if (item.ayes != null) return `${pretty} (${item.ayes} aye)`
  if (item.nays != null) return `${pretty} (${item.nays} nay)`
  return pretty
}

export function decisionVideoHref(
  url: string | null | undefined,
  startSeconds: number | null | undefined,
): string | null {
  if (!url || !/^https?:\/\//.test(url)) return null
  if (startSeconds == null || startSeconds <= 0) return url
  try {
    const u = new URL(url)
    if (u.hostname === 'youtu.be' || u.hostname === 'youtube.com' || u.hostname.endsWith('.youtube.com')) {
      u.searchParams.set('t', `${Math.floor(startSeconds)}s`)
      return u.toString()
    }
  } catch {
    return url
  }
  return url
}

function isCloseVote(item: PlaceDecisionItem): boolean {
  return Boolean(item.is_split) || CLOSE_RESULTS.has((item.result ?? '').toLowerCase())
}

export function PlaceDecisionsView({
  placeName,
  items,
  closeCount,
  filter,
  pending,
  onFilterChange,
}: {
  placeName: string
  items: PlaceDecisionItem[]
  closeCount: number
  filter: PlaceDecisionFilter
  pending: boolean
  onFilterChange: (next: PlaceDecisionFilter) => void
}) {
  return (
    <section
      className="mt-10"
      aria-labelledby="place-decisions-heading"
      data-testid="place-decisions"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div>
          <h2 id="place-decisions-heading" className="text-2xl font-bold text-gray-900">
            Decided items in {placeName}
          </h2>
          <p className="mt-1 text-sm text-gray-600">{NEUTRAL_LINE}</p>
        </div>
        <div
          className="inline-flex rounded-md border border-gray-300 bg-white p-0.5 text-sm"
          role="group"
          aria-label="Filter decided items"
        >
          <button
            type="button"
            onClick={() => onFilterChange('all')}
            aria-pressed={filter === 'all'}
            className={`rounded px-3 py-1 font-medium ${filter === 'all' ? 'bg-gray-900 text-white' : 'text-gray-700 hover:bg-gray-100'}`}
          >
            All
          </button>
          <button
            type="button"
            onClick={() => onFilterChange('close')}
            aria-pressed={filter === 'close'}
            className={`rounded px-3 py-1 font-medium ${filter === 'close' ? 'bg-gray-900 text-white' : 'text-gray-700 hover:bg-gray-100'}`}
          >
            Close and failed{closeCount > 0 ? ` (${closeCount})` : ''}
          </button>
        </div>
      </div>

      {pending && <p className="mt-3 text-sm text-gray-600">Loading decided items…</p>}

      {!pending && items.length === 0 && (
        <p className="mt-3 rounded-lg border border-gray-200 bg-white p-4 text-sm text-gray-700">
          {filter === 'close'
            ? `No close or failed votes on record for ${placeName}.`
            : `No decided items on record for ${placeName}.`}
        </p>
      )}

      {items.length > 0 && (
        <ul className="mt-3 divide-y divide-gray-200 overflow-hidden rounded-lg border border-gray-200 bg-white">
          {items.map((item) => {
            const voteText = formatDecisionVoteLabel(item)
            const amountText = formatDecisionAmount(item.amount_usd)
            const dateText = formatDecisionDate(item.meeting_date)
            const watchUrl = decisionVideoHref(item.video_url, item.start_seconds)
            const locs = item.location_text ?? []
            const biz = item.businesses ?? []
            const hasPin = item.location_lat != null && item.location_lon != null
            const close = isCloseVote(item)
            return (
              <li
                key={item.meeting_decision_item_id}
                className="px-4 py-3"
                data-testid="place-decision-row"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <p className="font-medium text-gray-900">{item.title}</p>
                  <span
                    className={`shrink-0 rounded px-2 py-0.5 text-xs font-medium ${
                      close
                        ? 'bg-amber-50 text-amber-900 ring-1 ring-amber-200'
                        : 'bg-gray-100 text-gray-800'
                    }`}
                  >
                    {voteText}
                  </span>
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-gray-600">
                  {dateText && <span>{dateText}</span>}
                  {amountText && <span className="font-medium text-gray-800">{amountText}</span>}
                  {locs.length > 0 && (
                    <span data-testid="decision-locations">
                      {hasPin ? 'Pinned: ' : 'Location: '}
                      {locs.join(', ')}
                    </span>
                  )}
                  {biz.length > 0 && (
                    <span data-testid="decision-businesses">Organizations: {biz.join(', ')}</span>
                  )}
                  {item.topic_query_id && item.topic_title && (
                    <Link
                      to={`/stories/${encodeURIComponent(item.topic_query_id)}`}
                      className="text-blue-700 hover:underline"
                    >
                      {item.topic_title}
                    </Link>
                  )}
                  {watchUrl && (
                    <a
                      href={watchUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-blue-700 hover:underline"
                    >
                      Watch moment
                    </a>
                  )}
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}

export default function PlaceDecisionsList({
  jurisdictionId,
  placeName,
}: {
  jurisdictionId: string
  placeName: string
}) {
  const [filter, setFilter] = useState<PlaceDecisionFilter>('all')
  const query = useQuery({
    queryKey: ['town', 'decisions', jurisdictionId, filter],
    queryFn: () => fetchPlaceDecisions(jurisdictionId, filter, 50),
    staleTime: 10 * 60_000,
    retry: 1,
  })

  if (query.isError) return null
  const data = query.data
  if (!query.isPending && (!data || (data.total === 0 && filter === 'all'))) return null

  return (
    <PlaceDecisionsView
      placeName={placeName}
      items={data?.items ?? []}
      closeCount={data?.close_count ?? 0}
      filter={filter}
      pending={query.isPending}
      onFilterChange={setFilter}
    />
  )
}
