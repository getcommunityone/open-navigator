// Every kind of result on one page (#5277, owner 2026-12-24: "default to select all"): a few of each, with a way to the
// whole list. Each list loads when the reader gets near it: one request for every kind at once runs out of time.
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import api from '../../lib/api'
import PanelSkeleton from '../loading/PanelSkeleton'

export interface AllListKind {
  key: string
  label: string
  /** The list's own count, as the menu shows it; "—" when it didn't come back. */
  count: string
}

/** How many of each kind the All view shows. */
export const ALL_PER_KIND = 3

function AllList<T>({ kind, params, renderRows, onSeeAll }: {
  kind: AllListKind
  params: Record<string, unknown>
  renderRows: (key: string, rows: T[]) => ReactNode
  onSeeAll: (key: string) => void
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
  const request = { ...params, types: kind.key, limit: ALL_PER_KIND, page: 1 }
  const { data, isError, isFetching, refetch } = useQuery({
    queryKey: ['unified-search-all', request],
    queryFn: async () => (await api.get('/search/', { params: request })).data,
    enabled: near,
  })
  const rows = (data?.results?.[kind.key] ?? []) as T[]
  const failed = isError || Boolean(data?.timed_out_types?.includes(kind.key))
  if (data && !failed && rows.length === 0) return null
  return (
    <section ref={ref} className="mb-8" aria-label={kind.label} data-testid={`search-all-${kind.key}`} style={data || failed ? undefined : { minHeight: 280 }}>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2 border-b border-gray-200 pb-1">
        <h3 className="text-lg font-semibold text-gray-900">
          {kind.label} <span className="font-normal text-gray-500">{kind.count}</span>
        </h3>
        <button type="button" onClick={() => onSeeAll(kind.key)} className="min-h-[44px] font-semibold text-[#0f766e] underline">
          See all
        </button>
      </div>
      {failed ? (
        <p role="status" className="text-gray-600">
          This list took too long.{' '}
          <button type="button" onClick={() => void refetch()} disabled={isFetching} className="font-semibold text-[#0f766e] underline">
            {isFetching ? 'Trying again…' : 'Try again'}
          </button>
        </p>
      ) : data ? (
        renderRows(kind.key, rows)
      ) : (
        <PanelSkeleton what={kind.label.toLowerCase()} minHeight={200} />
      )}
    </section>
  )
}

export default function AllResults<T>({ kinds, ...rest }: {
  kinds: AllListKind[]
  params: Record<string, unknown>
  renderRows: (key: string, rows: T[]) => ReactNode
  onSeeAll: (key: string) => void
}) {
  return (
    <>
      {kinds.map((kind) => (
        <AllList key={kind.key} kind={kind} {...rest} />
      ))}
    </>
  )
}
