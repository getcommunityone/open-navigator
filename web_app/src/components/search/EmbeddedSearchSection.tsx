import { useEffect, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Search } from 'lucide-react'
import api from '../../lib/api'
import { internalMeetingUrl } from '../../lib/meetingHref'
import { useScrollToHash } from '../../hooks/useScrollToHash'

interface SearchResultItem {
  id: string
  type: string
  title?: string
  name?: string
  snippet?: string
  excerpt?: string
  subtitle?: string
  date?: string
  url?: string
  jurisdiction_id?: string
}

interface SearchResponse {
  results?: SearchResultItem[]
  items?: SearchResultItem[]
  total?: number
}

export interface EmbeddedSearchSectionProps {
  /** Place label shown explicitly so the reader knows the search scope (e.g. "Tuscaloosa, AL" or "National"). */
  scopeLabel: string
  stateCode?: string
  city?: string | null
  heading?: string
  /** Optional className for outer spacing to match the host page. */
  className?: string
}

function resultHref(item: SearchResultItem): string | null {
  if (item.type === 'jurisdiction' && item.id) return `/jurisdiction/${encodeURIComponent(item.id)}`
  if (item.type === 'decision' && item.id) return `/decisions/${encodeURIComponent(item.id)}`
  if (item.type === 'meeting' || item.type === 'transcript') {
    return internalMeetingUrl(item.id) ?? (item.id ? `/meetings/${encodeURIComponent(item.id)}` : null)
  }
  if (item.type === 'legislation' && item.id) return `/legislation/${encodeURIComponent(item.id)}`
  if (item.type === 'person' && item.id) return `/person/${encodeURIComponent(item.id)}`
  if (item.url && item.url.startsWith('/')) return item.url
  return null
}

/**
 * Embedded `#search` section at the bottom of Your Town and National (`/stories`) (#5277).
 * Results render inline without leaving the page. Reads `?q=` so old `/search?...` links
 * redirected to `#search` run the same query automatically.
 */
export default function EmbeddedSearchSection({
  scopeLabel,
  stateCode,
  city,
  heading = 'Search',
  className = '',
}: EmbeddedSearchSectionProps) {
  useScrollToHash(true)
  const [sp, setSp] = useSearchParams()
  const initialQ = (sp.get('q') ?? '').trim()
  const [draft, setDraft] = useState(initialQ)
  const [query, setQuery] = useState(initialQ)

  useEffect(() => {
    const urlQ = (sp.get('q') ?? '').trim()
    setDraft(urlQ)
    setQuery(urlQ)
  }, [sp])

  const params = new URLSearchParams()
  if (query) params.set('q', query)
  if (stateCode) params.set('state', stateCode)
  if (city) params.set('city', city)
  const urlType = sp.get('type') || sp.get('types')
  if (urlType) params.set('types', urlType)
  params.set('limit', '12')

  const { data, isFetching, isError } = useQuery({
    queryKey: ['embedded-search', query, stateCode ?? '', city ?? '', urlType ?? ''],
    enabled: query.length >= 2,
    staleTime: 60_000,
    queryFn: async () => {
      const res = await api.get<SearchResponse>(`/api/search?${params.toString()}`)
      return res.data
    },
  })

  const items = data?.results ?? data?.items ?? []

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    const next = draft.trim()
    setQuery(next)
    const updated = new URLSearchParams(sp)
    if (next) updated.set('q', next)
    else updated.delete('q')
    setSp(updated, { replace: true })
  }

  return (
    <section
      id="search"
      data-testid="embedded-search"
      aria-labelledby="embedded-search-heading"
      style={{ scrollMarginTop: 'var(--site-header-h, 104px)' }}
      className={`mt-10 rounded-xl border border-stone-200 bg-white p-6 shadow-sm ${className}`}
    >
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="embedded-search-heading" className="text-xl font-bold text-stone-900">
          {heading}
        </h2>
        <p className="text-sm text-stone-600" data-testid="embedded-search-scope">
          Searching in <strong className="font-semibold text-stone-900">{scopeLabel}</strong>
        </p>
      </div>

      <form onSubmit={onSubmit} className="flex flex-wrap gap-2" role="search" aria-label={`Search in ${scopeLabel}`}>
        <div className="relative min-w-[220px] flex-1">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400"
            aria-hidden="true"
          />
          <input
            type="search"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder={`Search meetings, decisions, bills in ${scopeLabel}…`}
            aria-label={`Search in ${scopeLabel}`}
            data-testid="embedded-search-input"
            className="w-full rounded-lg border border-stone-300 bg-white py-2.5 pl-9 pr-3 text-sm text-stone-900 placeholder:text-stone-400 focus:border-teal-700 focus:outline-none focus:ring-2 focus:ring-teal-700/20"
          />
        </div>
        <button
          type="submit"
          className="rounded-lg bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-teal-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700"
        >
          Search
        </button>
      </form>

      {query.length > 0 && query.length < 2 && (
        <p className="mt-4 text-sm text-stone-600">Type at least 2 characters to search.</p>
      )}

      {isFetching && (
        <p className="mt-4 text-sm text-stone-600" aria-live="polite">
          Searching {scopeLabel}…
        </p>
      )}

      {isError && (
        <p className="mt-4 text-sm text-red-700" role="alert">
          Search could not load right now. Try again in a moment.
        </p>
      )}

      {!isFetching && !isError && query.length >= 2 && items.length === 0 && (
        <p className="mt-4 text-sm text-stone-600">
          No results found for &ldquo;{query}&rdquo; in {scopeLabel}.
        </p>
      )}

      {!isFetching && !isError && items.length > 0 && (
        <ul className="mt-4 divide-y divide-stone-200" data-testid="embedded-search-results">
          {items.map((item) => {
            const href = resultHref(item)
            const title = item.title || item.name || 'Untitled record'
            const excerpt = item.snippet || item.excerpt || item.subtitle || ''
            return (
              <li key={`${item.type}-${item.id}`} className="py-3">
                <div className="flex flex-wrap items-baseline gap-2">
                  {href ? (
                    <Link to={href} className="text-sm font-semibold text-teal-800 hover:underline">
                      {title}
                    </Link>
                  ) : (
                    <span className="text-sm font-semibold text-stone-900">{title}</span>
                  )}
                  <span className="rounded bg-stone-100 px-1.5 py-0.5 text-[11px] font-medium uppercase tracking-wide text-stone-600">
                    {item.type}
                  </span>
                  {item.date && <span className="text-xs text-stone-500">{item.date}</span>}
                </div>
                {excerpt && <p className="mt-1 line-clamp-2 text-xs text-stone-600">{excerpt}</p>}
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
