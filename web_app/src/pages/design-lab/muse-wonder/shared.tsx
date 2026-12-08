// Muse Wonder design lab — shared shell, scope, stories, meetings (#2116). Every figure comes from a live API
// value; missing data renders an honest empty state. Stance hues live only in the production maps (storyColors).
import { useMemo, useState, type ReactNode } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import api from '../../../lib/api'
import { highlightSnippet } from '../../../lib/highlight'
import { fetchTopicStates, fetchTopicMeetings, fetchTopicCaptionFacts } from '../../../api/topics'
import { fetchTopicUpcoming, type UpcomingItem } from '../../../api/topicUpcoming'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { base, TOPICS, STORY_DEFS, cleanSnippet, placePhrase, quoteScore, useLabScope, type TopicDef } from './data'
import './lab.css'


/* ---------------------------------- scope ---------------------------------- */
/* ---------------------------------- shell ---------------------------------- */
const CONCEPTS: Array<{ id: string; label: string; blurb: string }> = [
  { id: 'search', label: 'Search first', blurb: 'Ask, get an answer with sources' },
  { id: 'map', label: 'Map first', blurb: 'Explore by place' },
  { id: 'stories', label: 'Story first', blurb: 'Read the story, then act' },
]

export function LabShell({ concept, children }: { concept: string; children: ReactNode }) {
  const { label, state, city, setScope, withScope } = useLabScope()
  const [open, setOpen] = useState(false)
  const loc = useLocation()
  return (
    <div className="lab-muse-wonder">
      <a href="#mw-main" className="sr-only focus:not-sr-only focus:absolute focus:bg-white focus:p-3 focus:z-50">Skip to content</a>
      <header className="sticky top-0 z-40 border-b" style={{ background: 'rgba(251,249,245,.96)', borderColor: 'var(--mw-line)' }}>
        <div className="mw-wrap flex items-center gap-3 py-3">
          <Link to={withScope(base(concept))} className="flex items-center gap-2 no-underline" style={{ color: 'var(--mw-ink)' }}>
            <span aria-hidden="true" className="grid place-items-center rounded-full text-white font-bold" style={{ width: 36, height: 36, background: 'var(--mw-teal)' }}>C1</span>
            <span className="mw-display text-xl font-bold">CommunityOne</span>
            <span className="mw-mono hidden sm:inline text-[11px] uppercase tracking-widest" style={{ color: 'var(--mw-muted)' }}>Design lab · Muse Wonder</span>
          </Link>
          <nav aria-label="Concepts" className="ml-auto hidden md:flex gap-1">
            {CONCEPTS.map((c) => (
              <Link key={c.id} className="mw-navlink" aria-current={c.id === concept ? 'page' : undefined} to={withScope(base(c.id))}>{c.label}</Link>
            ))}
          </nav>
          <button type="button" className="mw-pill ml-auto md:ml-2 md:hidden" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Close menu' : 'Menu'}</button>
        </div>
        {open && (
          <nav aria-label="Concepts mobile" className="mw-wrap flex flex-col gap-1 pb-4 md:hidden">
            {CONCEPTS.map((c) => (
              <Link key={c.id} className="mw-navlink" aria-current={c.id === concept ? 'page' : undefined} to={withScope(base(c.id))} onClick={() => setOpen(false)}>{c.label} — {c.blurb}</Link>
            ))}
          </nav>
        )}
        <ScopeBar state={state} city={city} label={label} onBroaden={setScope} path={loc.pathname} />
      </header>
      <main id="mw-main">{children}</main>
      <footer className="mt-16 border-t" style={{ borderColor: 'var(--mw-line)' }}>
        <div className="mw-wrap py-8 text-sm flex flex-col gap-3" style={{ color: 'var(--mw-muted)' }}>
          <p><strong style={{ color: 'var(--mw-ink)' }}>How to read this page.</strong> Counts are real meetings, decisions and Census estimates from CommunityOne&apos;s live record. Colour on a stance map means a side only: <span style={{ color: '#B4443F', fontWeight: 700 }}>spoke against</span>, <span style={{ color: '#0F766E', fontWeight: 700 }}>spoke for</span>, <span style={{ color: '#6B4E75', fontWeight: 700 }}>spoke, no side</span>. Census shades are blue and never mean a side. Where a place has too little on record, the wider area is shown and labelled.</p>
          <p>Sources: local meeting recordings and transcripts, official meeting notices, and the U.S. Census Bureau American Community Survey. Private residents are named only as the record shows them (&ldquo;First L.&rdquo;). Design lab concept by Muse Wonder for <a className="mw-table-link" href="https://github.com/getcommunityone/open-navigator/issues/2116">issue #2116</a> — not the production homepage.</p>
        </div>
      </footer>
    </div>
  )
}

function ScopeBar({ state, city, label, onBroaden }: { state: string | null; city: string | null; label: string; onBroaden: (s: string | null, c: string | null) => void; path: string }) {
  return (
    <div className="border-t" style={{ borderColor: 'var(--mw-line)', background: '#fff' }}>
      <div className="mw-wrap flex items-center gap-2 py-2 text-sm" style={{ flexWrap: 'nowrap', overflowX: 'auto', whiteSpace: 'nowrap' }}>
        <span className="mw-chip" aria-live="polite">📍 Showing: {label}</span>
        {city && state && <button type="button" className="mw-pill" onClick={() => onBroaden(state, null)}>Broaden to all of {STATE_CODE_TO_NAME[state] ?? state} →</button>}
        {state && <button type="button" className="mw-pill" onClick={() => onBroaden(null, null)}>Broaden to National →</button>}
        {!state && <span style={{ color: 'var(--mw-muted)' }}>Search an address below to see your own place.</span>}
      </div>
    </div>
  )
}

/* ------------------------------- address search ------------------------------- */
interface GeoHit { display_name: string; name?: string; lat: string; lon: string; address?: Record<string, string> }
export function AddressSearch({ onPlace, autoFocus = false }: { onPlace?: (state: string, city: string | null, lat?: number, lon?: number) => void; autoFocus?: boolean }) {
  const { setScope } = useLabScope()
  const navigate = useNavigate()
  const [q, setQ] = useState('')
  const [hits, setHits] = useState<GeoHit[]>([])
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const search = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!q.trim()) return
    setBusy(true); setMsg('')
    try {
      const res = await fetch(`/api/geocode/search?q=${encodeURIComponent(q)}&limit=5`)
      const data = (await res.json()) as GeoHit[]
      setHits(Array.isArray(data) ? data : [])
      if (!data?.length) setMsg('No place found for that search. Try a city and state, like “Tuscaloosa, AL”.')
    } catch { setMsg('Place search is unavailable right now. You can still browse nationally below.') } finally { setBusy(false) }
  }
  const pick = (h: GeoHit) => {
    const iso = h.address?.['ISO3166-2-lvl4'] ?? ''
    const code = iso.replace('US-', '')
    const cityName = h.address?.city || h.address?.town || h.address?.village || h.name || null
    if (!code) { setMsg('That result is outside the United States, so there is no local record to show.'); return }
    if (onPlace) onPlace(code, cityName, Number(h.lat), Number(h.lon)); else setScope(code, cityName)
    setHits([]); setQ(h.display_name)
    navigate({ search: (() => { const p = new URLSearchParams(window.location.search); p.set('state', code); if (cityName) p.set('city', cityName); else p.delete('city'); return `?${p}` })() }, { preventScrollReset: true })
  }
  return (
    <div>
      <form onSubmit={search} role="search" aria-label="Find your place" className="flex flex-col sm:flex-row gap-2">
        <label className="sr-only" htmlFor="mw-address">Your address or city</label>
        <input id="mw-address" type="search" autoFocus={autoFocus} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Your address or city — e.g. Tuscaloosa, AL" className="flex-1 rounded-full border px-5 py-3 bg-white" style={{ borderColor: 'var(--mw-line)', minHeight: 48 }} autoComplete="off" />
        <button type="submit" className="mw-btn justify-center" disabled={busy}>{busy ? 'Searching…' : 'Find my place'}</button>
      </form>
      <p className="text-sm mt-2" style={{ color: 'var(--mw-muted)' }}>Your address is used once to find your area and is not stored.</p>
      {msg && <p role="status" className="text-sm mt-1" style={{ color: 'var(--mw-amber)' }}>{msg}</p>}
      {hits.length > 0 && (
        <ul className="mw-card mt-2 divide-y overflow-hidden" style={{ listStyle: 'none', padding: 0 }}>
          {hits.map((h, i) => (
            <li key={i}><button type="button" className="w-full text-left px-4 py-3 hover:bg-stone-50" onClick={() => pick(h)}>{h.display_name}</button></li>
          ))}
        </ul>
      )}
    </div>
  )
}

/* --------------------------------- topic pills -------------------------------- */
export function TopicPills({ value, onPick }: { value: string; onPick: (id: string) => void }) {
  return (
    <div aria-label="Topics" className="flex gap-2 overflow-x-auto py-1" role="group" style={{ scrollbarWidth: 'thin' }}>
      {TOPICS.map((t) => (
        <button key={t.id} type="button" className="mw-pill" aria-pressed={value === t.id} onClick={() => onPick(t.id)}>{t.label}</button>
      ))}
      <Link className="mw-pill" style={{ textDecoration: 'none', display: 'inline-flex', alignItems: 'center' }} to="/topics">More topics →</Link>
    </div>
  )
}

/* --------------------------------- story cards -------------------------------- */
export interface StoryData { count: number | null; countLabel: string; quote: string; quotePlace: string; quoteDate: string | null; speaker: string | null; sourceUrl: string | null; sourceLabel: string; widened: boolean; quoteWidened?: boolean; kind: 'spoken' | 'record' }

function useStory(def: TopicDef, state: string | null, city: string | null) {
  const isSearch = 'search' in def && Boolean(def.search)
  const topicQ = useQuery({
    queryKey: ['mw', 'story', def.id, state ?? '', ''],
    queryFn: () => fetchTopicStates(def.topicId!, { ...(state ? { state } : {}), quotes_per_state: 5 }),
    enabled: !isSearch, staleTime: 5 * 60_000, retry: 1,
  })
  const factsQ = useQuery({
    queryKey: ['mw', 'facts', def.id, state ?? '', city ?? ''],
    queryFn: () => fetchTopicCaptionFacts(def.id === 'license-plate-readers' ? 'license-plate-readers' : 'data-centers', state ?? undefined, city),
    enabled: !isSearch && Boolean(city), staleTime: 5 * 60_000, retry: 1,
  })
  const cityMeetingsQ = useQuery({
    queryKey: ['mw', 'city-meetings', def.id, state ?? '', city ?? ''],
    queryFn: () => fetchTopicMeetings(def.topicId!, { state: state!, city: city!, limit: 5 }),
    enabled: !isSearch && Boolean(state && city), staleTime: 5 * 60_000, retry: 1,
  })
  const searchQ = useQuery({
    queryKey: ['mw', 'search-story', def.id, state ?? '', city ?? ''],
    queryFn: async () => {
      const params: Record<string, string | number> = { q: def.search!, types: 'decisions', limit: 10 }
      if (state) params.state = state
      if (state && city) params.city = city
      const r = await api.get('/search/', { params })
      return r.data as { total_results: number; results: { decisions: Array<{ title: string; subtitle?: string; description?: string; url?: string; metadata?: { meeting_date?: string; jurisdiction?: string; state_code?: string } }> } }
    },
    enabled: isSearch, staleTime: 5 * 60_000, retry: 1,
  })
  const stateSearchQ = useQuery({
    queryKey: ['mw', 'search-story-state', def.id, state ?? ''],
    queryFn: async () => {
      const r = await api.get('/search/', { params: { q: def.search!, types: 'decisions', limit: 10, ...(state ? { state } : {}) } })
      return r.data as typeof searchQ.data
    },
    enabled: isSearch && Boolean(city) && (searchQ.data?.total_results ?? 1) === 0, staleTime: 5 * 60_000, retry: 1,
  })
  return useMemo<StoryData & { pending: boolean; error: boolean }>(() => {
    const scopeName = placePhrase(state, city)
    if (!isSearch) {
      if (topicQ.isPending) return { count: null, countLabel: '', quote: '', quotePlace: '', quoteDate: null, speaker: null, sourceUrl: null, sourceLabel: '', widened: false, kind: 'spoken' as const, pending: true, error: false }
      if (topicQ.isError || !topicQ.data) return { count: null, countLabel: '', quote: '', quotePlace: '', quoteDate: null, speaker: null, sourceUrl: null, sourceLabel: '', widened: false, kind: 'spoken' as const, pending: false, error: true }
      // Quote pool: the city's own meetings when a city is asked, else the scope's newest passages.
      const cityItems = cityMeetingsQ.data?.items ?? []
      const pool = city && cityItems.length ? cityItems : (topicQ.data.newest ?? [])
      const newest = pool.length ? pool.reduce((a, b) => (quoteScore(cleanSnippet(b.excerpt)) > quoteScore(cleanSnippet(a.excerpt)) ? b : a)) : undefined
      const quoteIsCity = Boolean(newest && (newest.jurisdiction_name ?? newest.city ?? '').toLowerCase().startsWith((city ?? '').toLowerCase()))
      const quoteWidened = Boolean(city && pool.length && !quoteIsCity)
      // A city count is used only when the caption facts really resolved to the city; otherwise the state count is
      // shown and labelled as the state count — never as "none on record" for the city.
      const cityCount = factsQ.data?.scope?.level === 'city' ? factsQ.data?.meetings : null
      const useCity = Boolean(city && typeof cityCount === 'number' && cityCount > 0)
      const count = useCity ? cityCount! : topicQ.data.total_meetings
      const widened = Boolean(city && !useCity)
      return {
        count,
        countLabel: widened ? `meetings counted for all of ${STATE_CODE_TO_NAME[state!] ?? state} (no separate ${city} count on record)` : `meetings in ${scopeName} where this came up`,
        quote: cleanSnippet(newest?.excerpt), quotePlace: [newest?.jurisdiction_name ?? newest?.city, newest?.state_code].filter(Boolean).join(', '),
        quoteDate: newest?.date ?? null, speaker: newest?.speaker_display_name ?? null,
        sourceUrl: newest?.video_url ?? newest?.meeting_url ?? null, sourceLabel: newest?.video_url ? 'Watch the moment' : 'Open the meeting',
        widened, quoteWidened, kind: 'spoken' as const, pending: false, error: false,
      }
    }
    const widened = Boolean(city && (searchQ.data?.total_results ?? 0) === 0 && (stateSearchQ.data?.total_results ?? 0) > 0)
    const data = widened ? stateSearchQ.data : searchQ.data
    if (searchQ.isPending || (widened && stateSearchQ.isPending)) return { count: null, countLabel: '', quote: '', quotePlace: '', quoteDate: null, speaker: null, sourceUrl: null, sourceLabel: '', widened: false, kind: 'spoken' as const, pending: true, error: false }
    if (searchQ.isError || !data) return { count: null, countLabel: '', quote: '', quotePlace: '', quoteDate: null, speaker: null, sourceUrl: null, sourceLabel: '', widened: false, kind: 'spoken' as const, pending: false, error: true }
    const decisions = data.results.decisions ?? []
    // Prefer a decision whose record actually contains the searched phrase (whole words), not just a company or
    // authority name that contains it; then the best whole-sentence excerpt.
    const phrase = def.id === 'taxes' ? /\bproperty tax(es|ation)?\b/i : def.id === 'healthcare' ? /\b(health insurance|clinic|hospital|healthcare costs?)\b/i : null
    const plainOf = (d: (typeof decisions)[number]) => cleanSnippet(d.description).replace(/<[^>]+>/g, '')
    const scored = decisions.map((d) => ({ d, score: (phrase && phrase.test(plainOf(d)) ? 4 : 0) + quoteScore(cleanSnippet(d.description)) }))
    const item = (scored.length ? scored.reduce((a, b) => (b.score > a.score ? b : a)).d : undefined)
    return {
      count: data.total_results,
      countLabel: widened ? `decisions counted for all of ${STATE_CODE_TO_NAME[state!] ?? state} — none on record for ${city} yet` : `decisions in ${scopeName} matching “${def.search}”`,
      quote: cleanSnippet(item?.description), quotePlace: item?.subtitle ?? '', quoteDate: item?.metadata?.meeting_date ?? null, speaker: null,
      sourceUrl: item?.url ?? null, sourceLabel: 'Open the decision record', widened, kind: 'record' as const, pending: false, error: false,
    }
  }, [isSearch, topicQ, factsQ, cityMeetingsQ, searchQ, stateSearchQ, state, city, def])
}

const STORY_COPY: Record<string, { title: string; lede: string }> = {
  'data-centers': { title: 'Data centers', lede: 'Where big computing buildings are proposed — and what neighbours said at the meeting.' },
  'license-plate-readers': { title: 'Flock cameras', lede: 'License plate readers on public roads: who asked for them, and who objected.' },
  taxes: { title: 'Local taxes', lede: 'Property tax decisions your local board actually voted on, in their own words.' },
  healthcare: { title: 'Healthcare', lede: 'County health insurance, clinics and hospital decisions from the meeting record.' },
}
export function StoryCard({ def, state, city }: { def: TopicDef; state: string | null; city: string | null }) {
  const s = useStory(def, state, city)
  const copy = STORY_COPY[def.id] ?? { title: def.label, lede: '' }
  if (s.pending) return <div className="mw-skel" aria-label={`Loading ${copy.title}`} />
  return (
    <article className="mw-card p-5 flex flex-col gap-3">
      <p className="mw-eyebrow">{copy.title}</p>
      <p className="text-[15px] leading-snug" style={{ color: 'var(--mw-muted)' }}>{copy.lede}</p>
      {s.error || s.count === null ? (
        <p className="text-sm" style={{ color: 'var(--mw-muted)' }}>No data available for this place right now. Try broadening the scope above.</p>
      ) : s.count === 0 ? (
        <p className="text-sm" style={{ color: 'var(--mw-muted)' }}>Nothing on record for this scope yet. Broaden to the state or National above to see where it has come up.</p>
      ) : (
        <>
          <p><span className="mw-display text-4xl font-bold">{s.count.toLocaleString('en-US')}</span>{' '}<span className="text-sm" style={{ color: 'var(--mw-muted)' }}>{s.count === 1 ? s.countLabel.replace(/^meetings/, 'meeting').replace(/^decisions/, 'decision') : s.countLabel}</span></p>
          {s.quoteWidened && <p className="text-sm font-semibold rounded-lg px-3 py-2 m-0" style={{ background: '#fffbeb', border: '1px solid #fde68a' }}>No clean {city} passage on record yet — the passage below is the newest for all of {STATE_CODE_TO_NAME[state!] ?? state}.</p>}
          {s.quote ? (
            <figure className="m-0">
              {s.kind === 'record' ? (
                <>
                  <p className="mw-eyebrow" style={{ marginBottom: 4 }}>From the decision record</p>
                  <p className="m-0" style={{ fontSize: 15, lineHeight: 1.55 }}>{highlightSnippet(s.quote)}</p>
                </>
              ) : (
                <blockquote className="mw-quote m-0">{highlightSnippet(s.quote)}&rdquo;</blockquote>
              )}
              <figcaption className="text-sm mt-2" style={{ color: 'var(--mw-muted)' }}>
                {s.speaker ? `${s.speaker} · ` : ''}{s.quotePlace}{s.quoteDate && !s.quotePlace.includes(s.quoteDate) ? ` · ${s.quoteDate}` : ''}
                {s.sourceUrl && <> · <a className="mw-table-link" href={s.sourceUrl} target={s.sourceUrl.startsWith('http') ? '_blank' : undefined} rel="noreferrer">{s.sourceLabel}</a></>}
              </figcaption>
            </figure>
          ) : <p className="text-sm" style={{ color: 'var(--mw-muted)' }}>Meetings are on record, but no clean verbatim passage is available for this scope.</p>}
        </>
      )}
    </article>
  )
}

export function StoriesGrid({ state, city, exclude }: { state: string | null; city: string | null; exclude?: string }) {
  return (
    <div className="mw-story-grid">
      {STORY_DEFS.filter((d) => d.id !== exclude).map((d) => <StoryCard key={d.id} def={d} state={state} city={city} />)}
    </div>
  )
}

/* --------------------------------- meetings --------------------------------- */
export function UpcomingMeetings({ state, city }: { state: string | null; city: string | null }) {
  const dc = useQuery({ queryKey: ['mw', 'up', 'dc', state ?? '', city ?? ''], queryFn: () => fetchTopicUpcoming('data-centers', state, city, 6), staleTime: 5 * 60_000, retry: 1 })
  const flock = useQuery({ queryKey: ['mw', 'up', 'flock', state ?? '', city ?? ''], queryFn: () => fetchTopicUpcoming('license-plate-readers', state, city, 6), staleTime: 5 * 60_000, retry: 1 })
  const items: Array<UpcomingItem & { topicLabel: string }> = useMemo(() => {
    const byKey = new Map<string, UpcomingItem & { topicLabel: string }>()
    for (const [data, label] of [[dc.data, 'Data centers'], [flock.data, 'Flock cameras']] as const) {
      for (const i of data?.items ?? []) {
        const key = `${i.date}|${(i.title ?? '').toLowerCase()}|${i.jurisdiction_name ?? ''}`
        const hit = byKey.get(key)
        if (hit) { if (!hit.topicLabel.includes(label)) hit.topicLabel += ` · ${label}` } else byKey.set(key, { ...i, topicLabel: label })
      }
    }
    return [...byKey.values()].sort((a, b) => a.date.localeCompare(b.date)).slice(0, 6)
  }, [dc.data, flock.data])
  const broader = dc.data?.broader ?? flock.data?.broader
  if (dc.isPending || flock.isPending) return <div className="mw-skel" aria-label="Loading upcoming meetings" />
  return (
    <div className="mw-card p-5">
      <h3 className="mw-display text-xl font-bold m-0">Upcoming meetings</h3>
      <p className="text-sm mt-1" style={{ color: 'var(--mw-muted)' }}>Soonest first, for {city && state ? `${city}, ${state}` : state ? (STATE_CODE_TO_NAME[state] ?? state) : 'the United States'}. Links go to the official source.</p>
      {items.length === 0 ? (
        <p className="text-sm mt-3" style={{ color: 'var(--mw-muted)' }}>No upcoming meetings on record for this scope{broader ? <> — {broader.total.toLocaleString('en-US')} on record for {broader.label}. Broaden above to see them.</> : '.'}</p>
      ) : (
        <ul style={{ listStyle: 'none', padding: 0 }} className="m-0 mt-3 divide-y">
          {items.map((i) => (
            <li key={i.upcoming_id} className="py-3 flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-4">
              <span className="mw-mono text-sm font-semibold" style={{ color: 'var(--mw-teal-dark)', minWidth: 110 }}>{new Date(`${i.date}T12:00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}{i.time ? ` · ${i.time}` : ''}</span>
              <span className="flex-1"><strong>{i.title || i.body_name || 'Meeting'}</strong><span style={{ color: 'var(--mw-muted)' }}> — {i.jurisdiction_name ?? ''}{i.state_code ? `, ${i.state_code}` : ''} · {i.topicLabel}</span></span>
              <a className="mw-table-link" href={i.source_url} target="_blank" rel="noreferrer">{i.source_label || 'Official source'} ↗</a>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function TakePart({ state, city }: { state: string | null; city: string | null }) {
  const scope = city && state ? `${city}, ${state}` : state ? (STATE_CODE_TO_NAME[state] ?? state) : 'your area'
  const q = new URLSearchParams(); if (state) q.set('state', state); if (state && city) q.set('city', city)
  const qs = q.toString() ? `?${q}` : ''
  return (
    <section aria-label="Take part" className="mw-card p-5" style={{ background: 'var(--mw-teal-soft)', borderColor: '#99d5cf' }}>
      <h3 className="mw-display text-xl font-bold m-0">Take part in {scope}</h3>
      <div className="grid sm:grid-cols-3 gap-3 mt-4">
        <Link className="mw-btn justify-center" to="#mw-upcoming">Attend a meeting</Link>
        <Link className="mw-btn mw-btn-ghost justify-center" to={`/stories/data-centers${qs}`}>Follow a topic</Link>
        <Link className="mw-btn mw-btn-ghost justify-center" to={base('map') + (qs ? `${qs}&view=numbers` : '?view=numbers')}>See the numbers</Link>
      </div>
      <p className="text-sm mt-3 m-0" style={{ color: 'var(--mw-muted)' }}>Attending: open an official source link above for the agenda and how to comment. Following: a story page keeps the counts and quotes for your scope. Numbers: Census estimates for your place, with their year and source.</p>
    </section>
  )
}

export function SectionHead({ eyebrow, title, note }: { eyebrow: string; title: string; note?: string }) {
  return (
    <div className="mb-4">
      <p className="mw-eyebrow">{eyebrow}</p>
      <h2 className="mw-display text-3xl font-bold mt-1 mb-1">{title}</h2>
      {note && <p className="text-[15px] m-0" style={{ color: 'var(--mw-muted)' }}>{note}</p>}
    </div>
  )
}
