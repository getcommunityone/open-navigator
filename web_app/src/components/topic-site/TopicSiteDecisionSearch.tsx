import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import api from '../../lib/api'
import { highlightSnippet } from '../../lib/highlight'
import type { SiteSection } from '../../topicSites/topicSites'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'

/** What a decision row of `/api/search/` carries that this page shows. */
export interface DecisionHit {
  title: string
  /** The matched words, each inside `<mark>`. */
  description: string
  url?: string | null
  metadata: { jurisdiction?: string | null; state_code?: string | null; outcome?: string | null; meeting_date?: string | null }
}
interface DecisionSearch {
  corrected_query?: string | null
  type_totals?: { decisions?: number }
  results: { decisions?: DecisionHit[] }
}

export const PAGE = 20
const LINK = 'font-semibold text-teal-800 underline underline-offset-2'
const fmt = (n: number) => n.toLocaleString('en-US')

function when(iso: string | null | undefined): string | null {
  if (!iso) return null
  const d = new Date(`${iso.slice(0, 10)}T12:00:00`)
  return Number.isNaN(d.getTime()) ? null : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

/** Only rows that show the words that matched: without them the reader can't see why a decision is here. */
export const withEvidence = (hits: readonly DecisionHit[]) => hits.filter((h) => h.description?.includes('<mark>'))

export function DecisionHits({ hits }: { hits: readonly DecisionHit[] }) {
  return (
    <ul className="mt-4 divide-y divide-gray-200 border-y border-gray-200" data-testid="topic-site-decision-hits">
      {hits.map((h, i) => {
        const m = h.metadata
        const own = h.url?.startsWith('/') ? h.url : null
        return (
          <li key={h.url ?? i} className="py-4">
            <p className="text-lg font-semibold text-gray-900">{own ? <Link to={own} className="text-teal-800 underline underline-offset-2">{h.title}</Link> : h.title}</p>
            <p className="mt-0.5 text-sm text-gray-600">{[[m.jurisdiction, m.state_code].filter(Boolean).join(', '), when(m.meeting_date), m.outcome].filter(Boolean).join(' · ')}</p>
            <p className="mt-1 text-base text-gray-800">“{highlightSnippet(h.description)}”</p>
          </li>
        )
      })}
    </ul>
  )
}

/** Local decisions that use the page's words (#5264), newest first: the site's own search, for the town, state or country asked. */
export default function TopicSiteDecisionSearch({ search, stateCode, city }: { search: NonNullable<SiteSection['search']>; stateCode: string | null | undefined; city: string | null | undefined }) {
  const params = { q: search.q, types: 'decisions', sort: 'date_desc', ...(stateCode ? { state: stateCode } : {}), ...(stateCode && city ? { city } : {}) }
  const q = useQuery({
    queryKey: ['topic-site', 'decision-search', search.q, stateCode ?? '', city ?? ''],
    queryFn: async () => (await api.get<DecisionSearch>('/search/', { params: { ...params, limit: PAGE } })).data,
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const state = stateCode ? (STATE_CODE_TO_NAME[stateCode] ?? stateCode) : null
  const where = state ? (city ? `${city}, ${state}` : state) : 'the United States'
  if (q.isPending) return <div className="mt-8"><PanelSkeleton what="the decisions" minHeight={320} /></div>
  if (q.isError) return <div className="mt-8"><LoadError what="the decisions" onRetry={() => void q.refetch()} /></div>
  // Search falls back to a nearby spelling when nothing matches; those rows aren't about this page's words.
  const hits = q.data.corrected_query ? [] : withEvidence(q.data.results.decisions ?? [])
  const total = q.data.corrected_query ? 0 : (q.data.type_totals?.decisions ?? 0)
  return (
    <div className="mt-8" data-testid="topic-site-decision-search">
      {hits.length === 0 ? (
        <p className="text-base text-gray-700">We found no decision on {search.what} in {where}. There may be one in a meeting we haven’t read.</p>
      ) : (
        <>
          <p className="text-base text-gray-700">Decisions in {where} that mention {search.what}, newest first, with the words that matched.</p>
          <DecisionHits hits={hits} />
          {total > hits.length && (
            <p className="mt-4"><Link to={`/search?${new URLSearchParams(params)}`} className={LINK}>See all {fmt(total)} in Search</Link></p>
          )}
        </>
      )}
      <p className="mt-6 text-sm text-gray-600">An AI wrote each decision’s summary from the meeting’s record. It can miss some.</p>
    </div>
  )
}
