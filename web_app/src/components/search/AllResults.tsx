// Every kind of result on one page (#5277, owner 2026-12-24: "default to select all"; the way every search opens since
// #5568): a few of each in its own card, with its count and a way to the whole list. Each list loads when the reader gets
// near it: one request for every kind at once runs out of time.
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import api from '../../lib/api'
import { namesAPlace } from '../../utils/resultGroups'
import PanelSkeleton from '../loading/PanelSkeleton'

export interface AllListKind {
  key: string
  label: string
  /** The list's own count, as the tab above shows it; "—" when it didn't come back. */
  count: string
}

/** How many of each kind the All view shows. */
export const ALL_PER_KIND = 3

/** The one request behind a card. The Towns card and the question "do the words name a town?" share it. */
function useFew<T>(params: Record<string, unknown>, key: string, enabled: boolean) {
  const request = { ...params, types: key, limit: ALL_PER_KIND, page: 1 }
  return useQuery<{ results?: Record<string, T[] | undefined>; timed_out_types?: string[] }>({
    queryKey: ['unified-search-all', request],
    queryFn: async () => (await api.get('/search/', { params: request })).data,
    enabled,
  })
}

function AllList<T>({ kind, params, renderRows, onSeeAll, onEmpty }: {
  kind: AllListKind
  params: Record<string, unknown>
  renderRows: (key: string, rows: T[]) => ReactNode
  onSeeAll: (key: string) => void
  onEmpty: (key: string) => void
}) {
  const ref = useRef<HTMLElement>(null)
  const [near, setNear] = useState(() => typeof IntersectionObserver === 'undefined')
  useEffect(() => {
    const el = ref.current
    if (near || !el) return
    const observer = new IntersectionObserver(([entry]) => entry?.isIntersecting && setNear(true), { rootMargin: '150px 0px' })
    observer.observe(el)
    return () => observer.disconnect()
  }, [near])
  const { data, isError, isFetching, refetch } = useFew<T>(params, kind.key, near)
  const rows = data?.results?.[kind.key] ?? []
  const failed = isError || Boolean(data?.timed_out_types?.includes(kind.key))
  const isEmpty = Boolean(data) && !failed && rows.length === 0
  useEffect(() => {
    if (isEmpty) onEmpty(kind.key)
  }, [isEmpty, kind.key, onEmpty])
  if (isEmpty) return null
  const headingId = `search-all-${kind.key}-h`
  return (
    <section
      ref={ref}
      className="mb-5 rounded-2xl border border-stone-200 bg-white px-4 pb-2 pt-3 sm:px-6"
      aria-labelledby={headingId}
      data-testid={`search-all-${kind.key}`}
      style={data || failed ? undefined : { minHeight: 260 }}
    >
      <div className="flex items-center justify-between gap-3">
        <h3 id={headingId} className="font-display text-xl font-bold text-gray-900">
          {kind.label} <span className="font-sans text-base font-normal text-gray-600">{kind.count}</span>
        </h3>
        <button
          type="button"
          onClick={() => onSeeAll(kind.key)}
          aria-label={`See all: ${kind.label}, ${kind.count}`}
          className="min-h-[44px] shrink-0 text-sm font-semibold text-teal-800 underline underline-offset-4"
        >
          See all
        </button>
      </div>
      {failed ? (
        <p role="status" className="pb-3 text-gray-600">
          This list took too long.{' '}
          <button type="button" onClick={() => void refetch()} disabled={isFetching} className="min-h-[44px] font-semibold text-teal-800 underline">
            {isFetching ? 'Trying again…' : 'Try again'}
          </button>
        </p>
      ) : data ? (
        renderRows(kind.key, rows)
      ) : (
        <PanelSkeleton what={kind.label.toLowerCase()} minHeight={180} />
      )}
    </section>
  )
}

export default function AllResults<T extends { title: string; score?: number; metadata?: Record<string, unknown> | null }>({
  kinds, query, placeAsked, empty, ...rest
}: {
  /** In the order they show; Places moves to the front when the words name one. */
  kinds: AllListKind[]
  query: string
  /** The words were a town ("auburn alabama"), which the search turned into its place. */
  placeAsked: boolean
  params: Record<string, unknown>
  renderRows: (key: string, rows: T[]) => ReactNode
  onSeeAll: (key: string) => void
  /** Shown when every list came back empty: kinds whose count was late are offered here, and may hold nothing. */
  empty: ReactNode
}) {
  const [emptied, setEmptied] = useState<ReadonlySet<string>>(new Set())
  const onEmpty = useCallback((key: string) => setEmptied((was) => new Set(was).add(key)), [])
  const places = kinds.find((k) => k.key === 'jurisdictions')
  const few = useFew<T>(rest.params, 'jurisdictions', Boolean(places))
  // The order is settled before the cards are drawn, so none jumps over another.
  if (places && few.isLoading) return <PanelSkeleton what="the search results" minHeight={260} />
  const first = few.data?.results?.jurisdictions?.[0]
  const townFirst = Boolean(places) && (placeAsked || namesAPlace(first, query))
  if (kinds.every((k) => emptied.has(k.key))) return <>{empty}</>
  const ordered = townFirst ? [places!, ...kinds.filter((k) => k !== places)] : kinds
  return (
    <div data-testid="search-all">
      {ordered.map((kind) => (
        <AllList key={kind.key} kind={kind} {...rest} onEmpty={onEmpty} />
      ))}
    </div>
  )
}
