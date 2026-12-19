// #3244: the public obituary directory at /obituaries. Newest first, with search (?q=) and town and state filters
// (?city=&state=), read from the free public API. With nothing published it shows a plain empty state, never a sample.
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  PAGE_SIZE,
  fetchObituaries,
  licenseLabel,
  placeLine,
  type PublicObituary,
  type PublicObituaryList,
} from '../api/obituaries'
import PageSkeleton from '../components/loading/PageSkeleton'
import { highlightSnippet } from '../lib/highlight'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'

export function LicenseBadge({ type, url }: { type: string; url?: string }) {
  const label = licenseLabel(type)
  const cls = 'rounded-full border border-teal-700 px-2 py-0.5 text-xs font-medium text-teal-900'
  return url ? (
    <a className={cls} href={url} rel="license noreferrer" target="_blank" data-obit-license="">
      {label}
    </a>
  ) : (
    <span className={cls} data-obit-license="">
      {label}
    </span>
  )
}

/** The line every page states: the licence the notices are shared under. */
export function LicenseNote() {
  return (
    <p className="text-sm text-gray-700" data-obit-license-note="">
      Notices are shared under the license shown on each one: CC BY 4.0 (copy with credit) or CC0 (no credit needed).{' '}
      <Link className="underline" to="/obituaries/open-data">
        Reuse and open data
      </Link>
    </p>
  )
}

export function ObituaryCard({ o }: { o: PublicObituary }) {
  const place = placeLine(o)
  return (
    <li className="card space-y-1" data-obit-card="">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold text-gray-900">
          <Link className="underline" to={`/obituaries/${o.slug}`}>
            {o.full_name}
          </Link>
        </h2>
        <LicenseBadge type={o.license_type} url={o.license_url} />
      </div>
      <p className="text-sm text-gray-600">
        Died {o.death_date}
        {place ? ` · ${place}` : ''}
      </p>
      {o.match_snippet && (
        <blockquote className="line-clamp-3 border-l-4 border-gray-200 pl-3 text-sm text-gray-800">
          {highlightSnippet(o.match_snippet)}
        </blockquote>
      )}
      <p className="text-xs text-gray-600" data-obit-attribution="">
        {o.attribution}
      </p>
    </li>
  )
}

export interface DirectoryViewProps {
  data: PublicObituaryList | null
  loading: boolean
  error: boolean
  q: string
  city: string
  state: string
  page: number
  onSubmit: (e: FormEvent<HTMLFormElement>) => void
  onPage: (page: number) => void
}

/** Plain words for the active scope, so the label always matches the applied filter. */
export function scopeLabel(q: string, city: string, state: string): string {
  const where = city && state ? `${city}, ${STATE_CODE_TO_NAME[state] ?? state}` : city || (state ? STATE_CODE_TO_NAME[state] ?? state : '')
  const parts = [where || 'All places', q ? `matching “${q}”` : ''].filter(Boolean)
  return parts.join(' · ')
}

export function ObituaryDirectoryView(p: DirectoryViewProps) {
  const total = p.data?.total ?? 0
  const pages = Math.max(1, Math.ceil(total / (p.data?.limit ?? PAGE_SIZE)))
  const filtered = Boolean(p.q || p.city || p.state)
  return (
    <div className="mx-auto max-w-3xl space-y-4 p-4">
      <h1 className="text-2xl font-bold text-gray-900">Obituaries</h1>
      <p className="text-sm text-gray-700">
        Death notices from families and funeral homes, free to read and to reuse.{' '}
        <Link className="underline" to="/obituaries/submit">
          Share a notice
        </Link>
      </p>
      <LicenseNote />
      <form className="grid gap-2 sm:grid-cols-4" onSubmit={p.onSubmit} role="search" data-obit-filters="">
        <input className="rounded border border-gray-300 px-3 py-2 sm:col-span-2" name="q" type="search" defaultValue={p.q} placeholder="Search names and notices" aria-label="Search notices" />
        <input className="rounded border border-gray-300 px-3 py-2" name="city" type="text" defaultValue={p.city} placeholder="Town" aria-label="Town" />
        <select className="rounded border border-gray-300 px-3 py-2" name="state" defaultValue={p.state} aria-label="State">
          <option value="">All states</option>
          {Object.entries(STATE_CODE_TO_NAME)
            .sort((a, b) => a[1].localeCompare(b[1]))
            .map(([code, name]) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
        </select>
        <button className="rounded bg-teal-800 px-4 py-2 text-white sm:col-span-4" type="submit">
          Search
        </button>
      </form>
      <p className="text-sm font-medium text-gray-900" data-obit-scope="">
        {scopeLabel(p.q, p.city, p.state)}
        {p.data && !p.loading ? ` · ${total.toLocaleString()} ${total === 1 ? 'notice' : 'notices'}` : ''}
      </p>
      {p.error ? (
        <p role="alert" className="text-sm text-red-700" data-obit-error="">
          We couldn&apos;t load the notices. Try again in a moment.
        </p>
      ) : p.loading ? (
        <PageSkeleton what="the obituaries" />
      ) : p.data && p.data.items.length > 0 ? (
        <>
          <ul className="space-y-3">{p.data.items.map((o) => <ObituaryCard key={o.id} o={o} />)}</ul>
          {pages > 1 && (
            <nav className="flex items-center justify-between text-sm" aria-label="Pages">
              <button className="underline disabled:opacity-40" disabled={p.page <= 1} onClick={() => p.onPage(p.page - 1)}>
                Newer
              </button>
              <span>
                Page {p.page} of {pages}
              </span>
              <button className="underline disabled:opacity-40" disabled={p.page >= pages} onClick={() => p.onPage(p.page + 1)}>
                Older
              </button>
            </nav>
          )}
        </>
      ) : (
        <div className="card text-sm text-gray-700" role="status" data-obit-empty="">
          {filtered ? 'No published notices match this search.' : 'No notices have been published yet.'}
        </div>
      )}
    </div>
  )
}

export default function ObituaryDirectoryPage() {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const city = params.get('city') ?? ''
  const state = (params.get('state') ?? '').toUpperCase()
  const page = Math.max(1, Number(params.get('page')) || 1)
  const [data, setData] = useState<PublicObituaryList | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)

  useEffect(() => {
    const ctl = new AbortController()
    setLoading(true)
    setError(false)
    fetchObituaries({ q, city, state, page }, ctl.signal)
      .then((d) => setData(d))
      .catch(() => {
        if (!ctl.signal.aborted) {
          setData(null)
          setError(true)
        }
      })
      .finally(() => {
        if (!ctl.signal.aborted) setLoading(false)
      })
    return () => ctl.abort()
  }, [q, city, state, page])

  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const next = new URLSearchParams()
    for (const k of ['q', 'city', 'state']) {
      const v = String(f.get(k) ?? '').trim()
      if (v) next.set(k, v)
    }
    setParams(next)
  }
  const onPage = (n: number) => {
    const next = new URLSearchParams(params)
    if (n > 1) next.set('page', String(n))
    else next.delete('page')
    setParams(next)
  }
  return <ObituaryDirectoryView {...{ data, loading, error, q, city, state, page, onSubmit, onPage }} />
}
