import { FormEvent, useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { nominatimUsStateCode } from '../../../utils/stateMapping'
import { countyForAddress } from './census'
import { useLabPlace, type LabConcept } from './place'
import { PILL_TOPICS } from './topics'
import './lab.css'

const NAV: Record<LabConcept, { href: string; label: string }[]> = {
  search: [
    { href: '#answers', label: 'Answers' },
    { href: '#meetings', label: 'Meetings' },
    { href: '#take-part', label: 'Take part' },
    { href: '#where', label: 'Map' },
  ],
  map: [
    { href: '#explore', label: 'Explore' },
    { href: '#meetings', label: 'Meetings' },
    { href: '#take-part', label: 'Take part' },
  ],
  stories: [
    { href: '#lead', label: 'Story' },
    { href: '#stories', label: 'More stories' },
    { href: '#meetings', label: 'Meetings' },
    { href: '#take-part', label: 'Take part' },
  ],
}

export function LabFrame({
  concept,
  children,
}: {
  concept: LabConcept
  children: ReactNode
}) {
  const place = useLabPlace()
  const [open, setOpen] = useState(false)
  const title =
    concept === 'search' ? 'Search your town' : concept === 'map' ? 'Map your town' : 'Stories from your town'
  useEffect(() => {
    document.title = `${title} · CommunityOne`
  }, [title])
  const links = NAV[concept]
  return (
    <div className="lab-grok font-sans text-stone-900">
      <a href="#main-content" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:bg-white focus:px-3 focus:py-2">
        Skip to content
      </a>
      <header className="sticky top-0 z-40 border-b border-stone-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex min-h-14 max-w-6xl flex-wrap items-center gap-x-3 gap-y-2 px-4 py-2">
          <button
            type="button"
            className="flex items-center gap-2 rounded-md"
            onClick={() => place.setPlace(null, null)}
          >
            <img src="/communityone_logo_64.png" alt="" width={28} height={28} />
            <span className="font-display text-lg leading-none">CommunityOne</span>
          </button>
          <nav aria-label="On this page" className="ml-4 hidden items-center gap-4 md:flex">
            {links.map((link) => (
              <a key={link.href} href={link.href} className="text-sm font-semibold text-stone-800 underline-offset-4 hover:underline">
                {link.label}
              </a>
            ))}
          </nav>
          <div className="ml-auto flex w-full items-center gap-2 sm:w-auto">
            <ScopeChip compact />
            <button
              type="button"
              className="inline-flex h-11 items-center rounded-md border border-stone-300 px-3 text-sm font-semibold md:hidden"
              aria-expanded={open}
              aria-controls="lab-grok-menu"
              onClick={() => setOpen((value) => !value)}
            >
              Menu
            </button>
          </div>
        </div>
        <div id="lab-grok-menu" className="lab-menu border-t border-stone-200 bg-white md:hidden" hidden={!open}>
          <nav aria-label="On this page" className="mx-auto flex max-w-6xl flex-col px-4 py-2">
            {links.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="border-b border-stone-100 py-3 text-base font-semibold"
                onClick={() => setOpen(false)}
              >
                {link.label}
              </a>
            ))}
          </nav>
        </div>
      </header>
      <main id="main-content">{children}</main>
      <footer className="mt-16 border-t border-stone-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-6 text-sm text-stone-700">
          <p>CommunityOne · Public meetings, in the record’s own words.</p>
          <Link className="font-semibold text-primary-700 underline" to="/about">
            About CommunityOne
          </Link>
        </div>
      </footer>
    </div>
  )
}

export function ScopeChip({ compact = false }: { compact?: boolean }) {
  const place = useLabPlace()
  return (
    <div className={`flex flex-wrap items-center gap-2 ${compact ? '' : 'mt-3'}`}>
      <span className={compact ? 'sr-only' : 'font-mono text-xs uppercase tracking-wide text-stone-700'}>Showing</span>
      <span className="max-w-full rounded-full bg-primary-700 px-3 py-1 text-left text-sm font-semibold text-white">{place.label}</span>
      {(place.city || place.stateCode) && (
        <button
          type="button"
          className="h-9 rounded-full border border-stone-300 bg-white px-3 text-sm font-semibold text-stone-900"
          onClick={place.broaden}
        >
          {place.city ? `All of ${place.stateName}` : 'National'}
        </button>
      )}
    </div>
  )
}

interface Hit {
  display_name?: string
  lat?: string
  lon?: string
  address?: Record<string, string>
}

export function AddressSearch({ id = 'lab-address' }: { id?: string }) {
  const place = useLabPlace()
  const listId = useId()
  const [text, setText] = useState('')
  const [hits, setHits] = useState<Hit[]>([])
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [active, setActive] = useState(-1)
  const timer = useRef<number | null>(null)

  async function lookup(query: string, limit: number): Promise<Hit[]> {
    const response = await fetch(`/api/geocode/search?q=${encodeURIComponent(query)}&limit=${limit}`)
    if (!response.ok) throw new Error('lookup failed')
    const data = (await response.json()) as Hit[] | { results?: Hit[] }
    return Array.isArray(data) ? data : data.results ?? []
  }

  async function choose(hit: Hit) {
    const state = nominatimUsStateCode(hit.address)
    const addr = hit.address ?? {}
    const city = addr.city || addr.town || addr.village || addr.municipality || addr.hamlet || null
    if (!state) {
      setError('That did not match a state in the United States.')
      return
    }
    setBusy(true)
    setError(null)
    let county: string | null = null
    const lon = Number(hit.lon)
    const lat = Number(hit.lat)
    if (Number.isFinite(lon) && Number.isFinite(lat)) {
      try {
        county = await countyForAddress(state, city, lon, lat)
      } catch {
        county = null
      }
    }
    place.setPlace(state, city, { county })
    setText(city ? `${city}, ${state}` : state)
    setHits([])
    setOpen(false)
    setBusy(false)
  }

  function onChange(value: string) {
    setText(value)
    setError(null)
    if (timer.current) window.clearTimeout(timer.current)
    if (value.trim().length < 3) {
      setHits([])
      setOpen(false)
      return
    }
    timer.current = window.setTimeout(() => {
      void lookup(value.trim(), 5)
        .then((rows) => {
          setHits(rows)
          setOpen(rows.length > 0)
          setActive(-1)
        })
        .catch(() => setError('The place search did not answer. Try again.'))
    }, 280)
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (active >= 0 && hits[active]) {
      await choose(hits[active])
      return
    }
    setBusy(true)
    try {
      const rows = await lookup(text.trim(), 1)
      if (!rows[0]) setError('No matching place. Try a city and state.')
      else await choose(rows[0])
    } catch {
      setError('The place search did not answer. Try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={onSubmit} className="relative" role="search">
      <label htmlFor={id} className="font-mono text-xs uppercase tracking-wide text-stone-700">
        Your city or address
      </label>
      <div className="mt-1 flex gap-2">
        <input
          id={id}
          value={text}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={(event) => {
            if (!open) return
            if (event.key === 'ArrowDown') {
              event.preventDefault()
              setActive((index) => Math.min(hits.length - 1, index + 1))
            } else if (event.key === 'ArrowUp') {
              event.preventDefault()
              setActive((index) => Math.max(0, index - 1))
            } else if (event.key === 'Escape') setOpen(false)
          }}
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          placeholder="Tuscaloosa, AL"
          autoComplete="off"
          className="h-12 min-w-0 flex-1 rounded-full border border-stone-300 bg-white px-4 text-base"
        />
        <button type="submit" className="h-12 shrink-0 rounded-full bg-primary-700 px-5 text-sm font-semibold text-white" disabled={busy}>
          {busy ? 'Finding…' : 'Find'}
        </button>
      </div>
      <p className="mt-2 text-sm text-stone-700">Your address is used once to find the area and is not stored.</p>
      {error && <p className="mt-1 text-sm font-semibold text-stone-900">{error}</p>}
      {open && (
        <ul id={listId} role="listbox" className="absolute z-20 mt-1 max-h-64 w-full overflow-auto rounded-xl border border-stone-200 bg-white py-1 shadow-md">
          {hits.map((hit, index) => (
            <li key={`${hit.lat}-${hit.lon}-${index}`} role="option" aria-selected={index === active}>
              <button
                type="button"
                className={`block w-full px-4 py-3 text-left text-sm ${index === active ? 'bg-stone-100' : ''}`}
                onClick={() => void choose(hit)}
              >
                {hit.display_name}
              </button>
            </li>
          ))}
        </ul>
      )}
    </form>
  )
}

export function TopicPills() {
  const place = useLabPlace()
  return (
    <div className="lab-pills" role="toolbar" aria-label="Topics">
      {PILL_TOPICS.map((topic) => {
        const on = place.topic === topic.id
        return (
          <button
            key={topic.id}
            type="button"
            aria-pressed={on}
            className={`h-10 shrink-0 rounded-full px-4 text-sm font-semibold ${on ? 'bg-primary-700 text-white' : 'border border-stone-300 bg-white text-stone-900'}`}
            onClick={() => place.patch({ topic: topic.id })}
          >
            {topic.label}
          </button>
        )
      })}
      <MoreTopics />
    </div>
  )
}

function MoreTopics() {
  const place = useLabPlace()
  const [open, setOpen] = useState(false)
  const more = useQueryTopics()
  return (
    <div className="relative shrink-0">
      <button
        type="button"
        className="h-10 rounded-full border border-stone-300 bg-white px-4 text-sm font-semibold"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        More
      </button>
      {open && (
        <ul className="absolute right-0 z-20 mt-1 max-h-72 w-64 overflow-auto rounded-xl border border-stone-200 bg-white p-1 shadow-md">
          {more.pending && <li className="px-3 py-2 text-sm">Loading topics…</li>}
          {more.names.map((name) => (
            <li key={name.id}>
              <a
                className="block rounded-lg px-3 py-2 text-sm font-semibold hover:bg-stone-100"
                href={`/stories/${encodeURIComponent(name.id)}?${place.stateCode ? `state=${place.stateCode}` : ''}${place.city ? `&city=${encodeURIComponent(place.city)}` : ''}`}
                onClick={() => setOpen(false)}
              >
                {name.label}
              </a>
            </li>
          ))}
          {!more.pending && more.names.length === 0 && <li className="px-3 py-2 text-sm">No other topics loaded.</li>}
        </ul>
      )}
    </div>
  )
}

function useQueryTopics() {
  const [names, setNames] = useState<{ id: string; label: string }[]>([])
  const [pending, setPending] = useState(true)
  useEffect(() => {
    let live = true
    void fetch('/api/topics')
      .then((response) => (response.ok ? response.json() : []))
      .then((rows: { query_id?: string; name?: string; source?: string; meeting_count?: number }[]) => {
        if (!live) return
        const known = new Set(PILL_TOPICS.map((topic) => topic.id))
        setNames(
          rows
            .filter((row) => row.source === 'curated' && row.query_id && !known.has(row.query_id) && (row.meeting_count ?? 0) > 0)
            .slice(0, 12)
            .map((row) => ({ id: row.query_id!, label: row.name || row.query_id! })),
        )
      })
      .catch(() => {
        if (live) setNames([])
      })
      .finally(() => {
        if (live) setPending(false)
      })
    return () => {
      live = false
    }
  }, [])
  return { names, pending }
}

export function TakePart() {
  const place = useLabPlace()
  const topic = PILL_TOPICS.find((item) => item.id === place.topic) ?? PILL_TOPICS[0]!
  const storyHref = topic.mode === 'meetings' ? `/stories/${topic.id}${place.stateCode ? `?state=${place.stateCode}` : ''}` : '#answers'
  const numbers = new URLSearchParams()
  numbers.set('view', 'numbers')
  if (place.stateCode) numbers.set('state', place.stateCode)
  if (place.city) numbers.set('city', place.city)
  if (place.countyGeoid) numbers.set('county', place.countyGeoid)
  if (place.metric) numbers.set('metric', place.metric)
  if (place.year) numbers.set('year', place.year)
  return (
    <section id="take-part" aria-labelledby="take-part-title" className="mx-auto mt-14 max-w-6xl px-4">
      <h2 id="take-part-title" className="font-display text-3xl">
        Take part
      </h2>
      <div className="mt-4 grid gap-3 md:grid-cols-3">
        <a href="#meetings" className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
          <p className="font-display text-xl">Attend a meeting</p>
          <p className="mt-2 text-sm text-stone-700">The soonest public meetings are listed with each government’s own link.</p>
        </a>
        <div className="rounded-2xl border border-stone-200 bg-white p-5 text-left shadow-sm">
          <button
            type="button"
            className="w-full text-left"
            aria-pressed={place.follow === topic.id}
            onClick={() => place.patch({ follow: place.follow === topic.id ? null : topic.id })}
          >
            <p className="font-display text-xl">Follow {topic.label}</p>
            <p className="mt-2 text-sm text-stone-700">
              {place.follow === topic.id
                ? `Following ${topic.label} on this page. This is not an account, and nothing is saved.`
                : 'Marks this topic on this page only. It is not an account, and nothing is saved.'}
            </p>
          </button>
          {topic.mode === 'meetings' && (
            <Link className="mt-3 inline-block text-sm font-semibold text-primary-700 underline" to={storyHref}>
              Open the full story
            </Link>
          )}
        </div>
        <Link to={`/design-lab/grok/map?${numbers.toString()}`} className="rounded-2xl bg-primary-700 p-5 text-white shadow-sm">
          <p className="font-display text-xl">See the numbers</p>
          <p className="mt-2 text-sm text-teal-50">Census figures for this place, beside a list you can read without the map.</p>
          <p className="mt-3 text-sm font-semibold underline">Open the place explorer</p>
        </Link>
      </div>
    </section>
  )
}
