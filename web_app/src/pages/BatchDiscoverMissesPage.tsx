import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  DISCOVER_MISS_ENTITIES,
  fetchDiscoverMisses,
  normalizeDiscoverMissEntity,
  type DiscoverMissRow,
} from '../api/batchJobs'
import { formatAgoCompact } from '../utils/dateTime'
import TableSkeleton from '../components/loading/TableSkeleton'

// #1592: the page behind the red failed count on the Discover row of Batch Job Status: every jurisdiction
// still missing a YouTube channel in the chosen Filter (cohort) and Scope (state). Both ride in the URL and
// the title states them, so the label and the numbers always describe the same filter.

const COHORT_LABEL: Record<string, string> = {
  data_centers: 'Data centers',
  priority: 'Priority states',
  all: 'All 50 states + DC',
}

const ENTITY_LABEL: Record<string, string> = {
  counties: 'County',
  cities: 'City',
  townships: 'Town or township',
  school_districts: 'School district',
  special_districts: 'Special district',
}

const ENTITY_CHIP: Record<string, string> = {
  counties: 'Counties',
  cities: 'Cities',
  townships: 'Towns and townships',
  school_districts: 'School districts',
  special_districts: 'Special districts',
}

const ENTITY_SEARCH_KIND: Record<string, string> = {
  counties: 'County',
  cities: 'City',
  townships: 'Township',
  school_districts: 'School District',
  // A special district's name already says what it is (water, fire, housing authority), so nothing is added.
  special_districts: '',
}

const STATUS_STYLE: Record<string, string> = {
  never_searched: 'bg-slate-100 text-slate-700',
  candidates_unaccepted: 'bg-amber-100 text-amber-900',
  site_error: 'bg-rose-100 text-rose-800',
  searched_no_match: 'bg-sky-100 text-sky-900',
}

const STATUS_ORDER = ['never_searched', 'candidates_unaccepted', 'site_error', 'searched_no_match']

const PAGE_SIZE = 50

type SortKey = 'state_code' | 'name' | 'entity' | 'status' | 'last_checked_at' | 'candidate_count' | 'checks_count'

const COLUMNS: { key: SortKey | null; label: string; title?: string }[] = [
  { key: 'state_code', label: 'State' },
  { key: 'name', label: 'Jurisdiction' },
  { key: 'entity', label: 'Type' },
  { key: 'status', label: 'Status' },
  { key: 'last_checked_at', label: 'Last searched', title: 'When a Discover run last tried this jurisdiction' },
  { key: 'checks_count', label: 'Handles tried', title: 'Channel URLs Discover checked (handle patterns, search hits)' },
  { key: 'candidate_count', label: 'Candidates', title: 'Channels found but not accepted as this jurisdiction’s channel' },
  { key: null, label: 'Website / last error' },
]

function youtubeSearchUrl(r: DiscoverMissRow): string {
  const kind = ENTITY_SEARCH_KIND[r.entity] ?? 'City'
  const name =
    !kind || /county|city|town|village|borough|school|district/i.test(r.name) ? r.name : `${r.name} ${kind}`
  return `https://www.youtube.com/results?search_type=channel&search_query=${encodeURIComponent(
    `${name} ${r.state_code} government meetings`,
  )}`
}

export default function BatchDiscoverMissesPage() {
  const [params, setParams] = useSearchParams()
  const cohortParam = params.get('cohort') || 'all'
  const cohort = cohortParam in COHORT_LABEL ? cohortParam : 'all'
  const state = (params.get('state') || '').toUpperCase()
  const entity = normalizeDiscoverMissEntity(params.get('entity'))
  const status = params.get('status') || ''
  const q = params.get('q') || ''
  const sortParam = params.get('sort') || ''
  const sort: SortKey = COLUMNS.some((c) => c.key === sortParam) ? (sortParam as SortKey) : 'last_checked_at'
  const dir = params.get('dir') === 'desc' ? 'desc' : 'asc'
  // Paging rides in the URL too, so refresh and back keep the page; any filter or sort change resets it.
  const offset = Math.max(0, Number.parseInt(params.get('offset') || '0', 10) || 0)
  const setOffset = (n: number) => {
    const next = new URLSearchParams(params)
    if (n > 0) next.set('offset', String(n))
    else next.delete('offset')
    setParams(next, { replace: true })
  }
  const [draft, setDraft] = useState(q)
  useEffect(() => setDraft(q), [q])

  const setParam = (key: string, value: string) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    next.delete('offset')
    setParams(next, { replace: true })
  }

  const { data, isLoading, isFetching, error } = useQuery({
    queryKey: ['batch-discover-misses', cohort, state, entity, status, q, sort, dir, offset],
    queryFn: () =>
      fetchDiscoverMisses({ cohort, state, entity, status, q, sort, dir, limit: PAGE_SIZE, offset }),
    placeholderData: keepPreviousData,
  })

  const cohortLabel = COHORT_LABEL[cohort] ?? cohort
  const stateLabel = state || 'All states'
  const back = `/admin/batch-jobs?cohort=${encodeURIComponent(cohort)}${state ? `&state=${state}` : ''}`
  const labels = data?.status_labels ?? {}
  const scopeTotal = Object.values(data?.status_counts ?? {}).reduce((a, b) => a + b, 0)
  const nowMs = Date.now()

  const onSort = (key: SortKey) => {
    const next = new URLSearchParams(params)
    if (sort === key) next.set('dir', dir === 'asc' ? 'desc' : 'asc')
    else {
      next.set('sort', key)
      next.set('dir', key === 'candidate_count' || key === 'checks_count' ? 'desc' : 'asc')
    }
    next.delete('offset')
    setParams(next, { replace: true })
  }

  const chip = (active: boolean) =>
    `rounded-full border px-2.5 py-1 text-xs font-medium ${
      active ? 'border-teal-600 bg-teal-600 text-white' : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
    }`

  return (
    <div className="mx-auto max-w-7xl space-y-4 px-4 py-6">
      <div>
        <Link to={back} className="text-xs font-medium text-teal-700 hover:underline">
          ← Back to Batch Job Status
        </Link>
        <h1 className="mt-1 text-xl font-semibold text-slate-900">
          Discover misses
          <span className="ml-2 text-base font-normal text-slate-500">
            · {cohortLabel} · {stateLabel}
          </span>
        </h1>
        <p className="text-xs text-slate-500">
          Jurisdictions with no YouTube channel on their scraped record. With no type, status or search filter, the
          count matches the failed count on the Discover row.
        </p>
      </div>

      {error ? (
        <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
          Discover misses are unavailable: {(error as Error).message}
        </div>
      ) : null}

      {data ? (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-slate-500">Status</span>
            <button type="button" className={chip(!status)} onClick={() => setParam('status', '')}>
              All · {scopeTotal.toLocaleString()}
            </button>
            {STATUS_ORDER.map((s) => (
              <button
                key={s}
                type="button"
                className={chip(status === s)}
                onClick={() => setParam('status', status === s ? '' : s)}
              >
                {labels[s] ?? s} · {(data.status_counts[s] ?? 0).toLocaleString()}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-slate-500">Type</span>
            <button type="button" className={chip(!entity)} onClick={() => setParam('entity', '')}>
              All
            </button>
            {DISCOVER_MISS_ENTITIES.map((e) => (
              <button
                key={e}
                type="button"
                className={chip(entity === e)}
                onClick={() => setParam('entity', entity === e ? '' : e)}
              >
                {ENTITY_CHIP[e]} · {(data.entity_counts[e] ?? 0).toLocaleString()}
              </button>
            ))}
            <form
              className="ml-auto flex items-center gap-2"
              onSubmit={(ev) => {
                ev.preventDefault()
                setParam('q', draft.trim())
              }}
            >
              <input
                value={draft}
                onChange={(ev) => setDraft(ev.target.value)}
                placeholder="Search name, id, website"
                className="w-56 rounded-md border border-slate-300 px-2 py-1 text-xs"
              />
              <button type="submit" className="rounded-md bg-slate-800 px-2.5 py-1 text-xs font-medium text-white">
                Search
              </button>
            </form>
          </div>
        </div>
      ) : null}

      {isLoading ? (
        <TableSkeleton
          what="the discover misses"
          columns={COLUMNS.map((c) => ({ head: c.label }))}
          rows={8}
          gridClass="grid grid-cols-[4rem_2fr_1fr_1.2fr_1fr_0.8fr_0.8fr_2fr] items-center gap-3"
          rowHeight={44}
        />
      ) : null}

      {data && data.total === 0 ? (
        <div className="rounded-md border border-slate-200 bg-white px-4 py-6 text-center text-sm text-slate-600">
          No jurisdictions missing a channel for this filter.
        </div>
      ) : null}

      {data && data.total > 0 ? (
        <div className={`overflow-x-auto rounded-lg border border-slate-200 bg-white ${isFetching ? 'opacity-70' : ''}`}>
          <table className="min-w-full text-xs">
            <thead className="bg-slate-50 text-left text-slate-500">
              <tr>
                {COLUMNS.map((c) => (
                  <th key={c.label} className="px-3 py-2 font-medium" title={c.title}>
                    {c.key ? (
                      <button type="button" className="hover:text-slate-800" onClick={() => onSort(c.key!)}>
                        {c.label}
                        {sort === c.key ? (dir === 'asc' ? ' ▲' : ' ▼') : ''}
                      </button>
                    ) : (
                      c.label
                    )}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.rows.map((r) => (
                <tr key={`${r.entity}-${r.state_code}-${r.geoid}-${r.jurisdiction_id}`} className="align-top">
                  <td className="px-3 py-2 font-medium text-slate-700">{r.state_code}</td>
                  <td className="px-3 py-2">
                    <div className="font-medium text-slate-900">{r.name || '—'}</div>
                    <div className="text-[11px] text-slate-400">{r.jurisdiction_id || r.geoid}</div>
                  </td>
                  <td className="px-3 py-2 text-slate-700">{ENTITY_LABEL[r.entity] ?? r.entity}</td>
                  <td className="px-3 py-2">
                    <span className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${STATUS_STYLE[r.status] ?? ''}`}>
                      {labels[r.status] ?? r.status}
                    </span>
                  </td>
                  <td
                    className="whitespace-nowrap px-3 py-2 text-slate-700"
                    title={r.last_checked_at || 'No Discover run has recorded a search'}
                  >
                    {r.last_checked_at ? formatAgoCompact(r.last_checked_at, nowMs) : '—'}
                  </td>
                  <td className="px-3 py-2 tabular-nums text-slate-700">{r.checks_count || '—'}</td>
                  <td className="px-3 py-2 tabular-nums text-slate-700">{r.candidate_count || '—'}</td>
                  <td className="max-w-md px-3 py-2">
                    <div className="flex flex-wrap gap-3">
                      {r.website_url ? (
                        <a
                          href={r.website_url}
                          target="_blank"
                          rel="noreferrer"
                          className="break-all text-teal-700 hover:underline"
                        >
                          {r.website_url.replace(/^https?:\/\//, '')}
                        </a>
                      ) : (
                        <span className="text-slate-400">No website on record</span>
                      )}
                      <a
                        href={youtubeSearchUrl(r)}
                        target="_blank"
                        rel="noreferrer"
                        className="whitespace-nowrap text-slate-600 hover:underline"
                      >
                        Search YouTube ↗
                      </a>
                    </div>
                    {r.last_error ? (
                      <div className="mt-1 break-words font-mono text-[11px] text-rose-700">{r.last_error}</div>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="flex items-center justify-between border-t border-slate-100 px-3 py-2 text-xs text-slate-600">
            <span>
              {(offset + 1).toLocaleString()}–{Math.min(offset + PAGE_SIZE, data.total).toLocaleString()} of{' '}
              {data.total.toLocaleString()}
            </span>
            <span className="flex gap-2">
              <button
                type="button"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                className="rounded border border-slate-300 px-2 py-0.5 disabled:opacity-40"
              >
                ← Prev
              </button>
              <button
                type="button"
                disabled={offset + PAGE_SIZE >= data.total}
                onClick={() => setOffset(offset + PAGE_SIZE)}
                className="rounded border border-slate-300 px-2 py-0.5 disabled:opacity-40"
              >
                Next →
              </button>
            </span>
          </div>
        </div>
      ) : null}
    </div>
  )
}
