// Muse Wonder design lab — shared shell, scope, stories, meetings (#2116). Every figure comes from a live API
// value; missing data renders an honest empty state. Stance hues live only in the production maps (storyColors).
import { useMemo, useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import api from '../../../lib/api'
import { highlightSnippet } from '../../../lib/highlight'
import { fetchTopicStates, fetchTopicMeetings, fetchTopicCaptionFacts, fetchTopicPlaces } from '../../../api/topics'
import { fetchTopicUpcoming, type UpcomingItem } from '../../../api/topicUpcoming'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { base, TOPICS, STORY_DEFS, cleanSnippet, dateParts, humanDate, isWeakMatch, placePhrase, quoteScore, stripTitleDate, transcriptNoise, useLabScope, type TopicDef } from './data'
import MeetingActions from '../../../components/actions/MeetingActions'
import OfficialActions from '../../../components/actions/OfficialActions'
import { fetchOfficialContacts } from '../../../api/officialContacts'
import { docsUrl } from '../../../utils/docsLinks'
import './lab.css'


/* ---------------------------------- scope ---------------------------------- */
/* ---------------------------------- shell ---------------------------------- */
// Real routes only (App.tsx): topics, meetings and events, Census data, about.
// The page's own sections, offered once, in the phone menu (#2116 round 18: no second link row).
const SECTIONS: Array<[string, string]> = [['mw-stories', 'Stories'], ['mw-take-part', 'Take part'], ['mw-where', 'Map'], ['mw-upcoming', 'Meetings'], ['mw-facts', 'Census']]

const MAIN_NAV: Array<{ to: string; label: string }> = [
  { to: '/browse-topics', label: 'Topics' },
  { to: '/events', label: 'Meetings' },
  { to: '/data-explorer', label: 'Census data' },
  { to: '/about', label: 'About' },
]

export function LabShell({ concept, children }: { concept: string; children: ReactNode }) {
  const { label, state, city, setScope, withScope } = useLabScope()
  const [open, setOpen] = useState(false)
  return (
    <div className="lab-muse-wonder">
      <a href="#mw-main" className="sr-only focus:not-sr-only focus:absolute focus:bg-white focus:p-3 focus:z-50">Skip to content</a>
      <header className="sticky top-0 z-40 border-b" style={{ background: 'rgba(251,249,245,.96)', borderColor: 'var(--mw-line)' }}>
        <div className="mw-wrap flex items-center gap-3 py-3">
          <Link to={withScope(base(concept))} className="flex items-center gap-2 no-underline" style={{ color: 'var(--mw-ink)' }}>
            <span aria-hidden="true" className="grid place-items-center rounded-full text-white font-bold" style={{ width: 36, height: 36, background: 'var(--mw-teal)' }}>C1</span>
            <span className="mw-display text-xl font-bold">CommunityOne</span>
          </Link>
          {/* #2116 round 18: one header row on desktop — the place sits beside the logo, then the site links. */}
          <span className="mw-desktop-only mw-header-scope"><ScopeBar inline state={state} city={city} label={label} onBroaden={setScope} /></span>
          <nav aria-label="Main" className="ml-auto mw-desktop-only gap-1">
            {MAIN_NAV.map((n) => <Link key={n.to} className="mw-navlink" to={n.to}>{n.label}</Link>)}
          </nav>
          <button type="button" className="mw-pill ml-auto mw-phone-only" aria-expanded={open} aria-controls="mw-menu" onClick={() => setOpen(!open)}>{open ? 'Close' : 'Menu'}</button>
        </div>
        {open && (
          <nav id="mw-menu" aria-label="Main" className="mw-wrap mw-phone-only mw-menu-sheet">
            {MAIN_NAV.map((n) => <Link key={n.to} className="mw-navlink" to={n.to} onClick={() => setOpen(false)}>{n.label}</Link>)}
          </nav>
        )}
        <div className="mw-phone-only mw-phone-scope"><ScopeBar state={state} city={city} label={label} onBroaden={setScope} /></div>
      </header>
      {/* #2116 round 19: on a phone the page's sections stay one tap away (the header there scrolls away). */}
      <nav aria-label="On this page" className="mw-phone-only mw-phone-sections">
        {SECTIONS.map(([id, l]) => <a key={id} href={`#${id}`}>{l}</a>)}
      </nav>
      <main id="mw-main">{children}</main>
      <footer className="mt-10 border-t" style={{ borderColor: 'var(--mw-line)' }}>
        <div className="mw-wrap py-8 text-sm flex flex-col gap-3" style={{ color: 'var(--mw-muted)' }}>
          {/* #2116 round 20: a real footer — the site's sections, and how to correct or remove how you are shown. */}
          <nav aria-label="Footer" className="mw-footer-nav">
            {MAIN_NAV.map((n) => <Link key={n.to} to={n.to}>{n.label}</Link>)}
            <a href={docsUrl('/legal/privacy-policy')}>Privacy</a>
            <a href={docsUrl('/legal/data-deletion')}>Correct or remove how you&apos;re shown</a>
          </nav>
          <p className="m-0">Sources: local meeting recordings and transcripts, official meeting notices, and the U.S. Census Bureau American Community Survey. Private residents are named only as the record shows them (&ldquo;First L.&rdquo;).</p>
        </div>
      </footer>
    </div>
  )
}

function ScopeBar({ state, city, label, onBroaden, inline = false }: { state: string | null; city: string | null; label: string; onBroaden: (s: string | null, c: string | null) => void; inline?: boolean }) {
  const [sheet, setSheet] = useState(false)
  const [editing, setEditing] = useState(false)
  const stateName = state ? (STATE_CODE_TO_NAME[state] ?? state) : ''
  const broaden = (
    <>
      {city && state && <button type="button" className="mw-scope-link" onClick={() => { onBroaden(state, null); setSheet(false) }}>Broaden to {stateName}</button>}
      {state && <button type="button" className="mw-scope-link" onClick={() => { onBroaden(null, null); setSheet(false) }}>National</button>}
    </>
  )
  if (inline) {
    // #2116 round 19: one place control — the current place opens a menu (wider areas, or another place).
    return (
      <span className="mw-scope-row mw-scope-inline">
        {editing ? (
          <span className="mw-scope-search"><AddressSearch compact autoFocus onDone={() => setEditing(false)} /></span>
        ) : (
          <span className="mw-place-menu">
            <button type="button" className="mw-place-btn" aria-expanded={sheet} aria-controls="mw-place-list" onClick={() => setSheet(!sheet)}>
              <span aria-hidden="true">📍</span> <span className="sr-only">Showing: </span>{label} <span aria-hidden="true" className="mw-caret">▾</span>
            </button>
            {sheet && (
              <span id="mw-place-list" className="mw-place-list" role="group" aria-label="Change place">
                {broaden}
                <button type="button" className="mw-scope-link" onClick={() => { setSheet(false); setEditing(true) }}>{state ? 'Another place…' : 'Enter your town…'}</button>
              </span>
            )}
          </span>
        )}
      </span>
    )
  }
  return (
    <div className="border-t" style={{ borderColor: 'var(--mw-line)', background: '#fff' }}>
      <div className="mw-wrap mw-scope-row">
        <span className="mw-scope-current" aria-live="polite"><span aria-hidden="true">📍</span> <span className="sr-only">Showing: </span>{label}</span>
        <span className="mw-desktop-only mw-scope-actions">
          {state && <span aria-hidden="true" className="mw-dot">·</span>}
          {broaden}
          {!editing ? (
            <button type="button" className="mw-scope-link" onClick={() => setEditing(true)}>{state ? 'Change place' : 'Your place'}</button>
          ) : (
            <span className="mw-scope-search"><AddressSearch compact autoFocus onDone={() => setEditing(false)} /></span>
          )}
        </span>
        {state && <span className="mw-phone-only mw-scope-chips">{broaden}</span>}
        <button type="button" className="mw-scope-link mw-phone-only ml-auto" aria-expanded={sheet} aria-controls="mw-scope-sheet" onClick={() => setSheet(!sheet)}>{sheet ? 'Close' : 'Change'}</button>
      </div>
      {sheet && (
        <div id="mw-scope-sheet" className="mw-wrap mw-phone-only pb-4 flex flex-col gap-2" role="region" aria-label="Change place">
          <AddressSearch compact onDone={() => setSheet(false)} />
        </div>
      )}
    </div>
  )
}

/* ------------------------------- address search ------------------------------- */
interface GeoHit { display_name: string; name?: string; lat: string; lon: string; address?: Record<string, string> }
export function AddressSearch({ onPlace, autoFocus = false, compact = false, onDone }: { onPlace?: (state: string, city: string | null, lat?: number, lon?: number) => void; autoFocus?: boolean; compact?: boolean; onDone?: () => void }) {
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
    setHits([]); setQ(h.display_name); onDone?.()
    navigate({ search: (() => { const p = new URLSearchParams(window.location.search); p.set('state', code); if (cityName) p.set('city', cityName); else p.delete('city'); return `?${p}` })() }, { preventScrollReset: true })
  }
  const list = hits.length > 0 && (
    <ul className="mw-card mt-2 divide-y overflow-hidden" style={{ listStyle: 'none', padding: 0, position: compact ? 'absolute' : undefined, zIndex: 50, minWidth: 280 }}>
      {hits.map((h, i) => (
        <li key={i}><button type="button" className="w-full text-left px-4 py-3 hover:bg-stone-50" style={{ minHeight: 44 }} onClick={() => pick(h)}>{h.display_name}</button></li>
      ))}
    </ul>
  )
  if (compact) {
    return (
      <div style={{ position: 'relative' }}>
        <form onSubmit={search} role="search" aria-label="Find your place" className="flex gap-2">
          <label className="sr-only" htmlFor="mw-address-compact">Your address or city</label>
          <input id="mw-address-compact" type="search" autoFocus={autoFocus} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Address or city" className="mw-input-compact" autoComplete="off" />
          <button type="submit" className="mw-btn" disabled={busy}>{busy ? '…' : 'Go'}</button>
        </form>
        {msg && <p role="status" className="text-sm mt-1" style={{ color: 'var(--mw-amber)' }}>{msg}</p>}
        {list}
      </div>
    )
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
      {list}
    </div>
  )
}

/* --------------------------------- topic pills -------------------------------- */
export function TopicPills({ value, onPick, only }: { value: string; onPick: (id: string) => void; only?: string[] }) {
  return (
    <div aria-label="Topics" className="mw-pill-row" role="group">
      {TOPICS.filter((t) => !only || only.includes(t.id)).map((t) => (
        <button key={t.id} type="button" className="mw-pill" aria-pressed={value === t.id} onClick={() => onPick(t.id)}>{t.label}</button>
      ))}
      <Link className="mw-pill" style={{ textDecoration: 'none', display: 'inline-flex', alignItems: 'center' }} to="/topics">More topics →</Link>
    </div>
  )
}

/* --------------------------------- story cards -------------------------------- */
export interface StoryData { recordTitle?: string | null; count: number | null; countLabel: string; quote: string; quotePlace: string; quoteDate: string | null; speaker: string | null; sourceUrl: string | null; sourceLabel: string; widened: boolean; quoteWidened?: boolean; kind: 'spoken' | 'record' }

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
      const params: Record<string, string | number> = { q: def.search!, types: 'decisions', limit: 25 }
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
      const r = await api.get('/search/', { params: { q: def.search!, types: 'decisions', limit: 25, ...(state ? { state } : {}) } })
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
      // A passage counts only when the topic is used as a topic, not just a name that contains it (#2116 review).
      type Item = NonNullable<typeof topicQ.data>['newest'][number]
      // Clean lines only when any exist: a garbled auto-transcript line is never the featured quote over a clean one.
      const strong = (items: Item[]) => {
        const ok = items.filter((m) => { const c = cleanSnippet(m.excerpt); return c && !isWeakMatch(c) })
        const clean = ok.filter((m) => { const c = cleanSnippet(m.excerpt); return transcriptNoise(c) < 2 && c.replace(/<[^>]+>/g, '').length >= 40 })
        return clean
      }
      const best = (items: Item[]) => (items.length ? items.reduce((a, b) => (quoteScore(cleanSnippet(b.excerpt)) > quoteScore(cleanSnippet(a.excerpt)) ? b : a)) : undefined)
      const inCity = (m: Item) => (m.jurisdiction_name ?? m.city ?? '').toLowerCase().startsWith((city ?? '').toLowerCase())
      const cityPool = city ? strong(cityMeetingsQ.data?.items ?? []).filter(inCity) : []
      const scopePool = strong(topicQ.data.newest ?? [])
      const newest = best(city ? (cityPool.length ? cityPool : scopePool) : scopePool)
      const quoteWidened = Boolean(city && newest && !inCity(newest))
      // A city count is used only when the caption facts really resolved to the city; otherwise the state count is
      // shown and labelled as the state count — never as "none on record" for the city.
      const cityCount = factsQ.data?.scope?.level === 'city' ? factsQ.data?.meetings : null
      const useCity = Boolean(city && typeof cityCount === 'number' && cityCount > 0)
      const count = useCity ? cityCount! : topicQ.data.total_meetings
      const widened = Boolean(city && !useCity)
      return {
        count,
        countLabel: `meetings in ${widened ? (STATE_CODE_TO_NAME[state!] ?? state) : scopeName} where this came up`,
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
    // Fresher records and records with a named town rank first (#2116 review: a 2018 or state-only quote reads stale).
    const dateOf = (d: (typeof decisions)[number]) => d.metadata?.meeting_date ?? /\((\d{4}-\d{2}-\d{2})\)/.exec(d.subtitle ?? '')?.[1] ?? null
    const ageYears = (d: (typeof decisions)[number]) => { const t = Date.parse(dateOf(d) ?? ''); return Number.isFinite(t) ? (Date.now() - t) / (365.25 * 864e5) : 99 }
    const fresh = (d: (typeof decisions)[number]) => { const a = ageYears(d); return a <= 1 ? 6 : a <= 2 ? 3 : a <= 4 ? 1 : 0 }
    const named = (d: (typeof decisions)[number]) => (d.metadata?.jurisdiction ? 3 : 0)
    const sameAsTitle = (d: (typeof decisions)[number]) => { const n = (t: string) => t.replace(/<[^>]+>/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); return n(cleanSnippet(d.description)).replace(/…$/, '').startsWith(n(d.title).slice(0, 40)) && n(cleanSnippet(d.description)).length <= n(d.title).length + 20 }
    const usable0 = decisions.filter((d) => cleanSnippet(d.description) && !isWeakMatch(cleanSnippet(d.description)))
    const usable = usable0.filter((d) => !sameAsTitle(d)).length ? usable0.filter((d) => !sameAsTitle(d)) : usable0
    const namedOnly = usable.filter((d) => d.metadata?.jurisdiction)
    // #2116 round 10: a topic with a defining phrase only shows a record that is about it (phrase in the title, or said
    // twice in the text), never one that names it in passing. No such record → the card's honest "no clear quote" state.
    const hits = (t: string) => (phrase ? (t.match(new RegExp(phrase.source, 'gi')) ?? []).length : 0)
    const about = (d: (typeof decisions)[number]) => !phrase || phrase.test(d.title ?? '') || hits(plainOf(d)) >= 2
    const scored = (namedOnly.length ? namedOnly : usable).filter(about).map((d) => ({ d, score: (phrase && phrase.test(plainOf(d)) ? 4 : 0) + quoteScore(cleanSnippet(d.description)) + fresh(d) + named(d) }))
    const item = (scored.length ? scored.reduce((a, b) => (b.score > a.score ? b : a)).d : undefined)
    return {
      count: data.total_results,
      countLabel: `decisions in ${widened ? (STATE_CODE_TO_NAME[state!] ?? state) : scopeName} on “${def.search}”`,
      quote: cleanSnippet(item?.description),
      quotePlace: [item?.metadata?.jurisdiction, item?.metadata?.state_code].filter(Boolean).join(', ') || (item?.subtitle ?? '').split(' • ').slice(-2, -1)[0] || '',
      quoteDate: item?.metadata?.meeting_date ?? (/\((\d{4}-\d{2}-\d{2})\)/.exec(item?.subtitle ?? '')?.[1] ?? null), speaker: null,
      recordTitle: item?.title ?? null,
      sourceUrl: item?.url ?? null, sourceLabel: 'Open the record', widened, quoteWidened: widened, kind: 'record' as const, pending: false, error: false,
    }
  }, [isSearch, topicQ, factsQ, cityMeetingsQ, searchQ, stateSearchQ, state, city, def])
}

const STORY_COPY: Record<string, { title: string; lede: string }> = {
  'data-centers': { title: 'Data centers', lede: 'Where big computing buildings are proposed — and what neighbours said at the meeting.' },
  'license-plate-readers': { title: 'Flock cameras', lede: 'License plate readers on public roads: who asked for them, and who objected.' },
  taxes: { title: 'Local taxes', lede: 'Property tax decisions your local board actually voted on, in their own words.' },
  healthcare: { title: 'Healthcare', lede: 'County health insurance, clinics and hospital decisions from the meeting record.' },
}
// #2116 round 12: on a phone the collapsed quote is cut around the matched words, never through them.
const isPhoneNow = () => typeof window !== 'undefined' && Boolean(window.matchMedia?.('(max-width: 640px)').matches)
export function StoryCard({ def, state, city }: { def: TopicDef; state: string | null; city: string | null }) {
  const s = useStory(def, state, city)
  const [more, setMore] = useState(false)
  const copy = STORY_COPY[def.id] ?? { title: def.label, lede: '' }
  const stateName = state ? (STATE_CODE_TO_NAME[state] ?? state) : ''
  if (s.pending) return <div className="mw-skel" aria-label={`Loading ${copy.title}`} />
  const ageMs = s.quoteDate ? Date.now() - Date.parse(s.quoteDate) : 0
  const when = humanDate(s.quoteDate) ? `${humanDate(s.quoteDate)}${ageMs > 365.25 * 864e5 ? ` (from ${s.quoteDate!.slice(0, 4)}, over a year ago)` : ''}` : null
  const norm = (t: string) => t.replace(/<[^>]+>/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()
  const titleRepeats = Boolean(s.recordTitle && norm(s.quote).startsWith(norm(s.recordTitle).slice(0, 40)))
  const label = s.count === 1 ? s.countLabel.replace(/^meetings/, 'meeting').replace(/^decisions/, 'decision') : s.countLabel
  return (
    <article className="mw-card mw-story p-5 flex flex-col gap-3" style={{ order: s.widened || s.quoteWidened || s.count === 0 ? 2 : 1 }}>
      <p className="mw-eyebrow m-0">{copy.title}</p>
      <p className="mw-lede m-0">{copy.lede}</p>
      {s.error || s.count === null ? (
        <p className="mw-note m-0">No data available for this place right now.</p>
      ) : s.count === 0 ? (
        <p className="mw-note m-0">Nothing on record for {placePhrase(state, city)} yet.</p>
      ) : (
        <>
          <p className="m-0"><span className="mw-display mw-num">{s.count.toLocaleString('en-US')}</span>{' '}<span className="mw-note">{label}</span></p>
          {(s.widened || s.quoteWidened) && city && (
            <p className="mw-scope-note m-0">{s.widened && s.quoteWidened ? `Showing ${stateName}: nothing in ${city} yet` : s.widened ? `Count is for all of ${stateName}` : `No quotable line from ${city}'s ${s.count === 1 ? 'meeting' : `${s.count} meetings`} · quote from ${s.quotePlace || `elsewhere in ${stateName}`}`}</p>
          )}
          {s.quote ? (
            <figure className="m-0">
              {s.kind === 'record' && s.recordTitle && !titleRepeats && <p className="mw-record-title m-0 mb-1">{s.recordTitle}</p>}
              <blockquote className="mw-quote m-0">{highlightSnippet(more || !isPhoneNow() ? s.quote : sentenceExcerpt(s.quote, 170))}</blockquote>
              {s.quote.replace(/<[^>]+>/g, '').length > 130 && <button type="button" className="mw-more mw-phone-only" aria-expanded={more} onClick={() => setMore(!more)}>{more ? 'Show less' : 'Read the full quote'}</button>}
              <figcaption className="mw-source">
                {[s.speaker, s.quotePlace, when, s.kind === 'record' ? 'Decision record' : 'Meeting recording, auto-transcribed'].filter(Boolean).join(' · ')}
                {s.sourceUrl && <> · <a className="mw-table-link" href={s.sourceUrl} target={s.sourceUrl.startsWith('http') ? '_blank' : undefined} rel="noreferrer">{s.kind === 'record' ? 'Open the record' : 'Watch the moment'}</a></>}
              </figcaption>
            </figure>
          ) : <p className="mw-note m-0">No clear, quotable line on record yet for {s.quoteWidened || s.widened ? (stateName || 'this state') : (city ?? (stateName || 'the United States'))}.{s.kind === 'record' && s.count > 0 && <> <Link className="mw-table-link" to={`/search?${new URLSearchParams({ q: def.search ?? def.id, ...(state ? { state } : {}) }).toString()}`}>{s.count === 1 ? 'See the decision →' : `See the ${s.count.toLocaleString('en-US')} decisions →`}</Link></>}{def.topicId && <> <Link className="mw-table-link" to={`/stories/${def.id}${state ? `?state=${state}${city ? `&city=${encodeURIComponent(city)}` : ''}` : ''}`}>See every meeting in the story</Link></>}</p>}
          <Link className="mw-table-link mw-card-follow" to="/feed-setup">Follow {copy.title.toLowerCase()}{s.widened && s.quoteWidened ? (stateName ? ` in ${stateName}` : '') : city ? ` in ${city}` : ''} →</Link>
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
type Upcoming = UpcomingItem & { topicLabel: string }

async function fetchMergedUpcoming(state: string | null, city: string | null): Promise<Upcoming[]> {
  const [dc, flock] = await Promise.all([
    fetchTopicUpcoming('data-centers', state, city, 6),
    fetchTopicUpcoming('license-plate-readers', state, city, 6),
  ])
  const byKey = new Map<string, Upcoming>()
  for (const [data, label] of [[dc, 'Data centers'], [flock, 'Flock cameras']] as const) {
    for (const i of data?.items ?? []) {
      const key = `${i.date}|${(i.title ?? '').toLowerCase()}|${i.jurisdiction_name ?? ''}`
      const hit = byKey.get(key)
      if (hit) { if (!hit.topicLabel.includes(label)) hit.topicLabel += ` · ${label}` } else byKey.set(key, { ...i, topicLabel: label })
    }
  }
  return [...byKey.values()].sort((a, b) => a.date.localeCompare(b.date)).slice(0, 6)
}

/** The meeting's first topic as a slug and in words, for the action events and messages. */
function topicOf(i: Upcoming): { slug: string; subject: string } {
  return i.topicLabel.startsWith('Flock') ? { slug: 'license-plate-readers', subject: 'Flock cameras' } : { slug: 'data-centers', subject: 'data centers' }
}

/** Upcoming meetings for the scope; a city with none falls back to its state, labelled. National only on request. */
function useUpcoming(state: string | null, city: string | null, national: boolean) {
  const own = useQuery({ queryKey: ['mw', 'upcoming', state ?? '', city ?? ''], queryFn: () => fetchMergedUpcoming(state, city), staleTime: 5 * 60_000, retry: 1 })
  const needState = Boolean(city && own.data && own.data.length === 0)
  const stateQ = useQuery({ queryKey: ['mw', 'upcoming', state ?? '', ''], queryFn: () => fetchMergedUpcoming(state, null), enabled: needState, staleTime: 5 * 60_000, retry: 1 })
  const needNational = Boolean(state && national)
  const nationalQ = useQuery({ queryKey: ['mw', 'upcoming', '', ''], queryFn: () => fetchMergedUpcoming(null, null), enabled: needNational, staleTime: 5 * 60_000, retry: 1 })
  const pending = own.isPending || (needState && stateQ.isPending) || (needNational && nationalQ.isPending)
  if (own.data?.length) return { pending, items: own.data, level: 'own' as const }
  if (needState && stateQ.data?.length) return { pending, items: stateQ.data, level: 'state' as const }
  if (needNational && nationalQ.data?.length) return { pending, items: nationalQ.data, level: 'national' as const }
  return { pending, items: [] as Upcoming[], level: 'none' as const, error: own.isError }
}

/** The city's government (from the topic places list) and its newest agenda on record (#2116 review: a citizen
 * with nothing scheduled on these topics still gets a real next step in their own town). */
interface MeetingDocs { meeting_count: number; meetings: Array<{ doc_date: string | null; body_name: string | null; documents: Array<{ document_type: string; document_url: string }> }> }
function useCityRecord(state: string | null, city: string | null) {
  const placesQ = useQuery({ queryKey: ['mw', 'places', 100001, state ?? ''], queryFn: () => fetchTopicPlaces(100001, state!), enabled: Boolean(state && city), staleTime: 5 * 60_000, retry: 1 })
  const place = (placesQ.data?.by_place ?? []).find((p) => (p.jurisdiction_name ?? '').toLowerCase() === (city ?? '').toLowerCase() && p.jurisdiction_type !== 'county')
    ?? (placesQ.data?.by_place ?? []).find((p) => (p.jurisdiction_name ?? '').toLowerCase().startsWith((city ?? '').toLowerCase()) && p.jurisdiction_type !== 'county')
  const docsQ = useQuery({
    queryKey: ['mw', 'docs', place?.jurisdiction_id ?? ''],
    queryFn: async () => (await api.get<MeetingDocs>(`/jurisdiction/${encodeURIComponent(place!.jurisdiction_id)}/meeting-documents`)).data,
    enabled: Boolean(place), staleTime: 30 * 60_000, retry: 1,
  })
  const withAgenda = (docsQ.data?.meetings ?? []).filter((m) => m.doc_date && m.documents.some((d) => d.document_type === 'agenda'))
  const newest = [...withAgenda].sort((a, b) => (b.doc_date ?? '').localeCompare(a.doc_date ?? ''))
  const latest = newest.find((m) => (m.body_name ?? '').toLowerCase() === 'council') ?? newest[0]
  return {
    pending: placesQ.isPending && Boolean(state && city),
    place,
    meetingsHref: place ? `/jurisdiction/${encodeURIComponent(place.jurisdiction_id)}/meetings` : null,
    meetingCount: docsQ.data?.meeting_count ?? null,
    latest: latest ? { date: latest.doc_date!, body: (latest.body_name ?? 'meeting').replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase()), url: latest.documents.find((d) => d.document_type === 'agenda')!.document_url } : null,
  }
}

interface BodyMember { member_name: string; role_title?: string | null; district?: string | null; is_current?: boolean }
interface GovBody { governing_body_id: string; body_name: string; is_primary?: boolean; meeting_count?: number | null; last_meeting_date?: string | null; member_count?: number | null; members?: BodyMember[] }
/** #2116 round 15: who decides in the reader's place, from the real governing-body roster (officials are public). */
function useBodies(jurisdictionId: string | null | undefined) {
  return useQuery({
    queryKey: ['mw', 'bodies', jurisdictionId ?? ''],
    queryFn: async () => (await api.get<{ bodies: GovBody[] }>(`/jurisdictions/${encodeURIComponent(jurisdictionId!)}/bodies`)).data,
    enabled: Boolean(jurisdictionId), staleTime: 30 * 60_000, retry: 1,
  })
}

/**
 * #2116 round 16: the phone quote keeps whole sentences: the sentence holding the first highlight, plus the one before
 * it while the result stays under `max` characters, so the excerpt reads on its own. Falls back to the whole quote.
 */
export function sentenceExcerpt(html: string, max: number): string {
  const sentences = html.match(/[^.!?]+[.!?]+["”’)]*\s*|[^.!?]+$/g)
  if (!sentences || sentences.length < 2) return html
  const plain = (t: string) => t.replace(/<[^>]+>/g, '')
  let i = sentences.findIndex((t) => /<mark/i.test(t))
  if (i < 0) i = 0
  let out = sentences[i]!.trim()
  if (i > 0 && plain(sentences[i - 1]! + out).length <= max) out = `${sentences[i - 1]!.trim()} ${out}`
  else if (i + 1 < sentences.length && plain(out + sentences[i + 1]!).length <= max) out = `${out} ${sentences[i + 1]!.trim()}`
  const start = sentences.slice(0, i).join('').length > 0 && !out.startsWith(sentences[0]!.trim())
  return `${start ? '… ' : ''}${out}`
}

function CityRecordLine({ state, city }: { state: string | null; city: string | null }) {
  const rec = useCityRecord(state, city)
  if (!city || !rec.meetingsHref) return null
  return (
    <p className="m-0 mt-2 text-[16px]">
      {rec.latest && <>Newest {city} agenda document we hold: <a className="mw-table-link" href={rec.latest.url} target="_blank" rel="noreferrer">{rec.latest.body}, {humanDate(rec.latest.date)} ↗</a>. </>}
      {rec.latest && (Date.now() - Date.parse(rec.latest.date)) / 864e5 > 90 && <span className="text-sm" style={{ color: 'var(--mw-muted)' }}>({Math.floor((Date.now() - Date.parse(rec.latest.date)) / (30.44 * 864e5))} months old; agendas for later meetings aren't collected yet.) </span>}
      <Link className="mw-table-link" to={rec.meetingsHref}>{rec.meetingCount ? `All ${rec.meetingCount.toLocaleString('en-US')} ${city} meetings →` : `All ${city} meetings →`}</Link>
    </p>
  )
}

/** #2116 round 20: nothing scheduled — one line, then the latest meeting on record as a normal meeting row. */
function NoUpcoming({ state, city, own, stateName, onNational }: { state: string | null; city: string | null; own: string; stateName: string; onNational: () => void }) {
  const rec = useCityRecord(state, city)
  const d = rec.latest ? dateParts(rec.latest.date) : null
  return (
    <div className="mw-card p-5">
      <h3 className="mw-display mw-h3 m-0">Upcoming meetings</h3>
      <p className="mw-note mt-1 mb-0">Nothing on data centers or Flock cameras is scheduled in {city ? `${city} or the rest of ${stateName}` : own} yet.</p>
      {rec.latest && (
        <ul style={{ listStyle: 'none', padding: 0 }} className="m-0 mt-2">
          <li className="mw-meeting">
            {d && <span className="mw-date" aria-hidden="true"><span>{d.month}</span><strong>{d.day}</strong></span>}
            <span className="flex-1 min-w-0">
              <span className="sr-only">{humanDate(rec.latest.date)}: </span>
              <strong className="block">{rec.latest.body} meeting</strong>
              <span className="mw-note">{city}, {state} · latest agenda on record</span>
            </span>
            <span className="mw-meeting-links"><a className="mw-table-link mw-meeting-link" href={rec.latest.url} target="_blank" rel="noreferrer">Agenda ↗</a></span>
          </li>
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 mt-3">
        {rec.meetingsHref && <Link className="mw-btn mw-btn-ghost mw-btn-sm" to={rec.meetingsHref}>{rec.meetingCount ? `All ${rec.meetingCount.toLocaleString('en-US')} ${city} meetings` : `All ${city} meetings`}</Link>}
        {state && <button type="button" className="mw-table-link" style={{ minHeight: 44 }} onClick={onNational}>Show meetings elsewhere in the U.S.</button>}
      </div>
    </div>
  )
}

export function UpcomingMeetings({ state, city }: { state: string | null; city: string | null }) {
  const [national, setNational] = useState(false)
  const [showAll, setShowAll] = useState(false)
  const up = useUpcoming(state, city, national)
  const stateName = state ? (STATE_CODE_TO_NAME[state] ?? state) : ''
  const own = placePhrase(state, city)
  if (up.pending) return <div className="mw-skel" aria-label="Loading upcoming meetings" />
  if (up.items.length === 0) {
    return <NoUpcoming state={state} city={city} own={own} stateName={stateName} onNational={() => setNational(true)} />
  }
  // #2116 round 18: two on a phone, three on a wider screen; the rest are one tap away.
  const shownMeetings = isPhoneNow() ? 2 : 3
  const note = up.level === 'state' ? `None scheduled in ${city}. Showing ${stateName}.` : up.level === 'national' ? `None scheduled in ${city ? `${city} or ${stateName}` : stateName}. Showing the United States.` : null
  return (
    <div className="mw-card p-5">
      <h3 className="mw-display mw-h3 m-0">Upcoming meetings</h3>
      <p className="mw-note mt-1 mb-0">Soonest first, on data centers and Flock cameras. Each links to the official agenda or notice.</p>
      {note && <p className="mw-widened mt-3 mb-0">{note}</p>}
      {up.level !== 'own' && <CityRecordLine state={state} city={city} />}
      <ul style={{ listStyle: 'none', padding: 0 }} className="m-0 mt-2">
        {up.items.slice(0, showAll ? undefined : shownMeetings).map((i) => {
          const d = dateParts(i.date)
          const title = stripTitleDate(i.title || i.body_name || 'Meeting')
          const rawLast = i.prior_meeting_date && i.matched_text ? cleanSnippet(i.matched_text) : ''
          const last = rawLast && transcriptNoise(rawLast) < 2 ? rawLast : ''
          return (
            <li key={i.upcoming_id} className="mw-meeting">
              {d && <span className="mw-date" aria-hidden="true"><span>{d.month}</span><strong>{d.day}</strong></span>}
              <span className="flex-1 min-w-0">
                <span className="sr-only">{humanDate(i.date)}{i.time ? `, ${i.time}` : ''}: </span>
                <strong className="block">{title}</strong>
                <span className="mw-note">{[i.jurisdiction_name, i.state_code].filter(Boolean).join(', ')}{i.time ? ` · ${i.time}` : ''}</span>{' '}
                {i.topicLabel.split(' · ').map((t) => <span key={t} className="mw-chip ml-1">{t}</span>)}
                {last && <span className="mw-last"><strong>Last time ({humanDate(i.prior_meeting_date)}):</strong> “{highlightSnippet(last)}”</span>}
              </span>
              <span className="mw-meeting-links">
                <a className="mw-table-link mw-meeting-link" href={i.source_url} target="_blank" rel="noreferrer">{i.source_label || 'Official source'} ↗</a>
                {/* #2116 round 18: the site's own Take action buttons (#2353), each firing its key event. */}
                <MeetingActions item={i} topic={topicOf(i).slug} subject={topicOf(i).subject} />
              </span>
            </li>
          )
        })}
      </ul>
      {!showAll && up.items.length > shownMeetings && <button type="button" className="mw-table-link mt-2" style={{ minHeight: 44 }} onClick={() => setShowAll(true)}>Show all {up.items.length} meetings</button>}
    </div>
  )
}

/** Contact your officials (#2360) inside Take part, shown only when the record holds an official phone or email. */
function ContactOfficials({ state, city }: { state: string; city: string }) {
  const q = useQuery({ queryKey: ['officials', 'contacts', state, city], queryFn: () => fetchOfficialContacts(state, city), staleTime: 30 * 60_000, retry: 1 })
  if (!q.data?.available || !q.data.officials?.length) return null
  return (
    <div className="mw-action mw-action-wide">
      <span className="mw-eyebrow">Contact {city}&apos;s officials</span>
      <strong>Call or email them about data centers, with a short script to read</strong>
      <OfficialActions topic="data-centers" stateCode={state} city={city} subject="data centers" />
    </div>
  )
}

/** The soonest meeting in scope as a Take action card: its official link plus Add to calendar and Send to someone. */
function NextMeetingAction({ item, scope }: { item: Upcoming; scope: string | null }) {
  const title = stripTitleDate(item.title || item.body_name || 'Meeting')
  return (
    <div className="mw-action">
      <span className="mw-eyebrow">{scope ? `Next meeting in ${scope}` : 'Soonest meeting on these topics'}</span>
      <strong>{title}, {humanDate(item.date)}</strong>
      <span className="mw-note">{[item.jurisdiction_name, item.state_code].filter(Boolean).join(', ')}{item.time ? ` · ${item.time}` : ''} · <a className="mw-table-link" href={item.source_url} target="_blank" rel="noreferrer">{item.source_label || 'Official source'} ↗</a></span>
      <MeetingActions item={item} topic={topicOf(item).slug} subject={topicOf(item).subject} />
    </div>
  )
}

export function TakePart({ state, city }: { state: string | null; city: string | null }) {
  const up = useUpcoming(state, city, false)
  const rec = useCityRecord(state, city)
  const scope = city && state ? city : state ? (STATE_CODE_TO_NAME[state] ?? state) : null
  // Only a meeting in the reader's own scope counts as "your next meeting"; a widened one is never presented as theirs.
  const next = scope && up.level === 'own' ? up.items[0] : undefined
  const bodiesQ = useBodies(city ? rec.place?.jurisdiction_id : null)
  const primary = (bodiesQ.data?.bodies ?? []).find((b) => b.is_primary) ?? bodiesQ.data?.bodies?.[0]
  // One row per person: a mayor can also be listed as a council member.
  const members = [...new Map((primary?.members ?? []).filter((m) => m.is_current !== false).map((m) => [m.member_name, m])).values()]
  const enterTown = !scope && (
    <button type="button" className="mw-action text-left" onClick={() => { window.dispatchEvent(new Event('mw-open-place')); window.scrollTo({ top: 0, behavior: 'smooth' }) }}>
      <span className="mw-eyebrow">Start with your place</span>
      <strong>See who decides in your town, when they meet, and how to reach them</strong>
      <span className="mw-btn mw-btn-sm self-start">Enter your town</span>
    </button>
  )
  const follow = (
    <Link className="mw-action mw-action-primary" to="/feed-setup">
      <span className="mw-eyebrow">Get updates</span>
      <strong>Follow data centers, Flock cameras and more{scope ? ` in ${scope}` : ' near you'}</strong>
      <span className="mw-btn mw-btn-sm self-start">Follow {scope ?? 'your area'}</span>
    </Link>
  )
  const whoDecides = primary && city && (
    <Link className="mw-action" to={rec.meetingsHref ?? '#mw-upcoming'}>
      <span className="mw-eyebrow">Who decides in {city}</span>
      <strong>{primary.body_name}{primary.member_count ? ` · ${primary.member_count} members` : ''}{primary.last_meeting_date ? `, last met ${humanDate(primary.last_meeting_date)}` : ''}</strong>
      <span className="mw-note">{members.slice(0, 4).map((m) => `${m.member_name}${m.district ? ` (${m.district})` : m.role_title ? ` (${m.role_title})` : ''}`).join(' · ')}{members.length > 4 ? ` · and ${members.length - 4} more` : ''}</span>
      <span className="mw-btn mw-btn-ghost mw-btn-sm self-start">See their meetings and votes</span>
    </Link>
  )
  return (
    <section aria-labelledby="mw-take-part" className="mw-take-part" id="mw-take-part-section">
      <h2 id="mw-take-part" className="mw-display mw-h2 m-0">{scope ? `Take part in ${scope}` : 'Take part where you live'}</h2>
      <div className="mw-action-grid mt-4">
        {/* A scoped page's own next meeting is its strongest action; the national list below already has the soonest. */}
        {next && <NextMeetingAction item={next} scope={scope} />}
        {enterTown}
        {whoDecides}
        {follow}
      </div>
      {city && state && <div className="mt-4"><ContactOfficials state={state} city={city} /></div>}
      {rec.meetingsHref && <p className="m-0 mt-3"><Link className="mw-table-link" to={rec.meetingsHref}>{rec.meetingCount ? `Browse all ${rec.meetingCount.toLocaleString('en-US')} ${city} meetings and agendas →` : `Browse ${city} meetings and agendas →`}</Link></p>}
    </section>
  )
}

export function SectionHead({ eyebrow, title, note }: { eyebrow: string; title: string; note?: string }) {
  return (
    <div className="mb-4">
      <p className="mw-eyebrow">{eyebrow}</p>
      <h2 className="mw-display mw-h2 mt-1 mb-1">{title}</h2>
      {note && <p className="mw-note m-0">{note}</p>}
    </div>
  )
}
