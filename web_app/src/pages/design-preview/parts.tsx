// Shared building blocks for the three homepage concepts (#2034). Spec: web_docs/docs/development/design-system.md.
import { useId, useState, type ReactNode } from 'react'
import { TILE_GRID, TOPIC_ICON } from './previewUtils'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { Link, useLocation } from 'react-router-dom'
import { CalendarDays, FileText, Info, MapPin, Menu, Search, ShieldCheck, Video } from 'lucide-react'
import { highlightSnippet } from '../../lib/highlight'
import { stateName } from '../../utils/routeMeta'
import MeetingThumbnail from '../../components/MeetingThumbnail'
import { geocodePlace, TOPICS, type PreviewMeeting, type PreviewQuote, type PreviewScope, type PreviewStory, type StateCount, type TopicKey } from './previewData'
import './designPreview.css'

const CONCEPTS = [
  { path: '/design-preview/search', label: 'A · Search first' },
  { path: '/design-preview/map', label: 'B · Map first' },
  { path: '/design-preview/stories', label: 'C · Story first' },
]

/** The reviewer's strip: says this is a preview and switches concepts, keeping the place in the URL. */
export function PreviewStrip({ scope }: { scope: PreviewScope }) {
  const { pathname } = useLocation()
  // Inside the comparison page's frame the strip would repeat the page's own switcher.
  if (typeof window !== 'undefined' && window.self !== window.top) return null
  return (
    <div className="c1-preview-strip" role="region" aria-label="Design preview controls">
      <div className="c1-wrap">
        <span>
          <strong>Design preview</strong> · not the live homepage
        </span>
        <nav aria-label="Concepts" style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
          <Link to={`/design-preview${scope.query()}`} aria-current={pathname === '/design-preview' ? 'page' : undefined}>
            Compare
          </Link>
          {CONCEPTS.map((c) => (
            <Link key={c.path} to={`${c.path}${scope.query()}`} aria-current={pathname === c.path ? 'page' : undefined}>
              {c.label}
            </Link>
          ))}
        </nav>
      </div>
    </div>
  )
}

export function BrandBar({ scope, children }: { scope: PreviewScope; children?: ReactNode }) {
  const links = (
    <>
      <Link to={`/stories${scope.query()}`}>Stories</Link>
      <Link to={`/search${scope.query({ type: 'meetings' })}`}>Meetings</Link>
      <Link to={`/browse-topics${scope.query()}`}>Topics</Link>
      <Link to="/data-explorer">Data explorer</Link>
    </>
  )
  return (
    <header className="c1-brandbar">
      <div className="c1-wrap">
        <Link to={`/${scope.query()}`} className="c1-logo" aria-label="CommunityOne home">
          <img src="/communityone_logo.svg" alt="" width={28} height={28} />
          <span>CommunityOne</span>
        </Link>
        <nav className="c1-nav" aria-label="Main">
          {links}
        </nav>
        <div className="c1-brandbar-end">
          {children}
          <details className="c1-menu">
            <summary aria-label="Menu">
              <Menu size={20} aria-hidden="true" />
              <span>Menu</span>
            </summary>
            <nav className="c1-menu-panel" aria-label="Main">
              {links}
            </nav>
          </details>
        </div>
      </div>
    </header>
  )
}

export function SampleBadge() {
  return (
    <span className="c1-badge c1-badge-sample" title="Shown only on the design preview when live data is unavailable">
      Sample, not real data
    </span>
  )
}

/** Address, city or ZIP → `?state=&city=` on this page (the scope every section reads). */
export function AddressSearch({
  scope,
  hero = false,
  label = 'Enter your address, city or ZIP',
  placeholder = 'Address, city or ZIP code',
  cta = 'Find decisions',
}: {
  scope: PreviewScope
  hero?: boolean
  label?: string
  placeholder?: string
  cta?: string
}) {
  const id = useId()
  // Show the place in effect, so people can see and edit it.
  const [text, setText] = useState(scope.city && scope.state ? `${scope.city}, ${scope.state}` : scope.stateLabel ?? '')
  const [busy, setBusy] = useState(false)
  const [miss, setMiss] = useState<string | null>(null)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    const q = text.trim()
    if (!q) return
    setBusy(true)
    setMiss(null)
    const place = await geocodePlace(q).catch(() => null)
    setBusy(false)
    if (place) {
      scope.setPlace(place.state, place.city)
      setText('')
    } else setMiss(q)
  }
  return (
    <form onSubmit={submit} role="search" aria-label="Find your place">
      <label htmlFor={id} className="c1-sr">
        {label}
      </label>
      <div className={`c1-search${hero ? ' is-hero' : ''}`}>
        <span className="c1-search-icon" aria-hidden="true">
          <MapPin size={hero ? 22 : 20} />
        </span>
        <input
          id={id}
          type="text"
          inputMode="search"
          autoComplete="street-address"
          placeholder={placeholder}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <button type="submit" className="c1-btn c1-btn-primary" disabled={busy}>
          <Search size={18} aria-hidden="true" />
          {busy ? 'Finding…' : cta}
        </button>
      </div>
      <p className="c1-search-msg" role="status" aria-live="polite">
        {miss && (
          <>
            We couldn't place “{miss}”.{' '}
            <Link to={`/search${scope.query({ q: miss })}`} style={{ color: 'inherit', fontWeight: 700 }}>
              Search the records for it instead
            </Link>
          </>
        )}
      </p>
    </form>
  )
}

/** The filter in effect, and one click to broaden it (web_app/CLAUDE.md scope rule). */
export function ScopeBar({ scope, prefix = 'Showing' }: { scope: PreviewScope; prefix?: string }) {
  return (
    <div className="c1-scope">
      <span>{prefix}</span>
      <span className="c1-scope-label">
        <MapPin size={14} aria-hidden="true" />
        {scope.label}
      </span>
      {scope.state && (
        <span className="c1-scope-broaden">
          {scope.city && (
            <button type="button" onClick={() => scope.setPlace(scope.state)}>
              All of {scope.state}
              <span className="c1-sr"> ({scope.stateLabel})</span>
            </button>
          )}
          <button type="button" onClick={() => scope.setPlace(null)}>
            National
          </button>
        </span>
      )}
    </div>
  )
}

/** One line above a story group when its cards had to widen past the chosen city, so mixed scopes are said once. */
export function ScopeSummary({ scope, stories }: { scope: PreviewScope; stories: PreviewStory[] }) {
  const wide = stories.filter((s) => s.scopeNote).length
  if (!scope.city || !wide) return null
  return (
    <p className="c1-scope-summary">
      <Info size={15} aria-hidden="true" />
      {wide === stories.length
        ? `${scope.city} has few records on these topics yet, so these counts cover all of ${scope.stateLabel}.`
        : `${scope.city} has few records on some topics yet, so ${wide} of ${stories.length} counts cover all of ${scope.stateLabel}. Each card says which.`}
    </p>
  )
}

/** Topics in one sideways-scrolling row. Buttons when `onSelect` is given (filters the page), links otherwise. */
export function TopicPills({
  scope,
  active,
  onSelect,
  label = 'Browse topics',
  allLabel,
}: {
  scope: PreviewScope
  active?: TopicKey | 'all' | null
  onSelect?: (k: TopicKey | 'all') => void
  label?: string
  allLabel?: string
}) {
  return (
    <div className="c1-pills">
      <span className="c1-pills-label" id="c1-pills-label">
        {label}
      </span>
      <ul aria-labelledby="c1-pills-label">
        {onSelect && allLabel && (
          <li>
            <button type="button" className="c1-pill" aria-pressed={active === 'all'} onClick={() => onSelect('all')}>
              {allLabel}
            </button>
          </li>
        )}
        {TOPICS.map((t) => {
          const Icon = TOPIC_ICON[t.key]
          const body = (
            <>
              <Icon aria-hidden="true" />
              {t.pill}
            </>
          )
          return (
            <li key={t.key}>
              {onSelect ? (
                <button type="button" className="c1-pill" aria-pressed={active === t.key} onClick={() => onSelect(t.key)}>
                  {body}
                </button>
              ) : (
                <Link
                  className="c1-pill"
                  to={t.slug ? `/stories/${t.slug}${scope.query()}` : `/search${scope.query({ q: t.search ?? '' })}`}
                >
                  {body}
                </Link>
              )}
            </li>
          )
        })}
        {/* More live stories from the catalog, as links. */}
        {[
          ['short-term-rentals', 'Short-term rentals'],
          ['water-fluoridation', 'Water fluoridation'],
          ['guns', 'Guns'],
          ['pickleball', 'Pickleball'],
        ].map(([slug, name]) => (
          <li key={slug}>
            <Link className="c1-pill" to={`/stories/${slug}${scope.query()}`}>
              {name}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

const fmtDate = (d: string | null) => {
  if (!d) return null
  const dt = new Date(`${d}T12:00:00`)
  return Number.isNaN(dt.getTime()) ? d : dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

const NAME_TO_CODE = new Map(TILE_GRID.map(([code]) => [stateName(code) ?? code, code]))
/** "Brewton, Alabama" → "Brewton, AL", so every source line names places the same way. */
const shortState = (place: string) => place.replace(/,\s*([A-Z][A-Za-z .]+)$/, (m, name: string) => (NAME_TO_CODE.has(name.trim()) ? `, ${NAME_TO_CODE.get(name.trim())}` : m))

export function Citation({ quote }: { quote: PreviewQuote }) {
  const Icon = quote.source.startsWith('Meeting') ? Video : FileText
  const inner = (
    <>
      <span className="c1-cite-dot" aria-hidden="true">
        <Icon />
      </span>
      {quote.source}
    </>
  )
  return (
    <span className="c1-cite">
      {quote.url ? (
        quote.url.startsWith('/') ? (
          <Link to={quote.url}>{inner}</Link>
        ) : (
          <a href={quote.url} target="_blank" rel="noreferrer">
            {inner}
            <span className="c1-sr"> (opens in a new tab)</span>
          </a>
        )
      ) : (
        <span className="c1-cite-src">{inner}</span>
      )}
      {(quote.place || quote.date) && (
        <span className="c1-cite-meta">
          {quote.place && <span>{shortState(quote.place)}</span>}
          {quote.date && <span className="c1-nowrap">{fmtDate(quote.date)}</span>}
        </span>
      )}
    </span>
  )
}

/** Says out loud when a card shows a wider place than the page's scope. */
export function ScopeNote({ text }: { text: string }) {
  return (
    <span className="c1-scope-note">
      <Info size={13} aria-hidden="true" />
      {text}
    </span>
  )
}

export function Stat({ story }: { story: PreviewStory }) {
  return (
    <div className="c1-stat">
      <span className={`c1-stat-figure${story.stat != null && story.stat < 5 ? ' is-small' : ''}`}>{story.stat == null ? '—' : story.stat.toLocaleString('en-US')}</span>
      <span className="c1-stat-label">{story.statLabel}</span>
      {story.scopeNote && <ScopeNote text={story.scopeNote} />}
    </div>
  )
}

const MEDIA_TINT: Record<TopicKey, [string, string]> = {
  'data-centers': ['#e3f1ee', '#0f766e'],
  surveillance: ['#e8ecf3', '#334155'],
  taxes: ['#fbefdc', '#9a4a07'],
  healthcare: ['#f6e7ea', '#9f1239'],
}

export function StoryMedia({ story }: { story: PreviewStory }) {
  const Icon = TOPIC_ICON[story.key]
  const [bg, fg] = MEDIA_TINT[story.key]
  return (
    <div className={`c1-card-media${story.quote?.videoId ? '' : ' is-placeholder'}`} style={{ background: bg }}>
      <div className="c1-media-icon" aria-hidden="true" style={{ color: fg }}>
        <Icon />
      </div>
      {story.quote?.videoId && (
        <div style={{ position: 'absolute', inset: 0 }}>
          <MeetingThumbnail videoId={story.quote.videoId} alt="" place={story.quote.place ?? undefined} date={fmtDate(story.quote.date) ?? undefined} className="h-full" />
        </div>
      )}
    </div>
  )
}

/** A data story card: kicker, headline, a labelled figure, the verbatim passage behind it and its source. */
export function StoryCard({ story, media = true, headingLevel = 3 }: { story: PreviewStory; media?: boolean; headingLevel?: 2 | 3 }) {
  const H = headingLevel === 2 ? 'h2' : 'h3'
  return (
    <article className="c1-card">
      {media && <StoryMedia story={story} />}
      <div className="c1-card-body">
        <div className="c1-card-head">
          <p className="c1-kicker">{story.eyebrow}</p>
          {story.sample && <SampleBadge />}
        </div>
        <H className="c1-h3 c1-card-title">
          <Link to={story.href}>{story.headline}</Link>
        </H>
        <Stat story={story} />
        {story.quote && (
          <figure style={{ margin: 0, display: 'flex', flexDirection: 'column', gap: 8, flex: 1 }}>
            <blockquote className="c1-quote">
              <p>{highlightSnippet(story.quote.text)}</p>
            </blockquote>
            <figcaption style={{ marginTop: 'auto' }}>
              <Citation quote={story.quote} />
            </figcaption>
          </figure>
        )}
        <div className="c1-card-foot">
          <span className="c1-go" aria-hidden="true">
            Explore the story&nbsp;→
          </span>
        </div>
      </div>
    </article>
  )
}

export function StoryCardSkeleton({ media = true }: { media?: boolean }) {
  return (
    <div className="c1-card" aria-hidden="true">
      {media && <div className="c1-card-media c1-skel" />}
      <div className="c1-card-body">
        <div className="c1-skel" style={{ height: 12, width: '40%' }} />
        <div className="c1-skel" style={{ height: 22, width: '85%' }} />
        <div className="c1-skel" style={{ height: 30, width: '30%' }} />
        <div className="c1-skel" style={{ height: 60 }} />
      </div>
    </div>
  )
}

export function MeetingList({ meetings, loading, empty, widened }: { meetings: PreviewMeeting[]; loading?: boolean; empty: string; widened?: string | null }) {
  if (loading)
    return (
      <div aria-busy="true" aria-label="Loading upcoming meetings">
        {[0, 1, 2].map((i) => (
          <div key={i} className="c1-skel" style={{ height: 64, marginBottom: 12 }} />
        ))}
      </div>
    )
  if (meetings.length === 0) return <p className="c1-empty">{empty}</p>
  return (
    <>
    {widened && (
      <p style={{ margin: '0 0 8px' }}>
        <ScopeNote text={widened} />
      </p>
    )}
    {meetings.some((m) => m.sample) && (
      <p className="c1-caption" style={{ margin: '0 0 8px' }}>
        No real upcoming meetings came back for this place, so the design preview shows samples.
      </p>
    )}
    <ul className="c1-meetings">
      {meetings.map((m) => {
        const d = m.date ? new Date(`${m.date}T12:00:00`) : null
        const Icon = TOPIC_ICON[m.topic]
        const topicName = TOPICS.find((t) => t.key === m.topic)?.pill
        return (
          <li key={m.id} className="c1-meeting">
            <div className="c1-date" aria-hidden={d ? 'true' : undefined}>
              {d ? (
                <>
                  <span className="c1-date-m">{d.toLocaleDateString('en-US', { month: 'short' })}</span>
                  <span className="c1-date-d">{d.getDate()}</span>
                </>
              ) : (
                <CalendarDays size={22} style={{ margin: '8px auto' }} aria-hidden="true" />
              )}
            </div>
            <div style={{ minWidth: 0 }}>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 4 }}>
                <span className="c1-badge">
                  <Icon size={12} aria-hidden="true" /> {topicName}
                </span>
                {m.sample && <SampleBadge />}
              </div>
              <p className="c1-meeting-title">{m.title ?? 'Meeting'}</p>
              <p className="c1-meeting-meta">
                {d && <span className="c1-sr">{fmtDate(m.date)} · </span>}
                {[m.body, m.place, m.time].filter(Boolean).join(' · ')}
              </p>
              {m.matched && <p className="c1-meeting-match">{highlightSnippet(m.matched)}</p>}
              <span className="c1-cite">
                {m.sourceUrl ? (
                  <a href={m.sourceUrl} target="_blank" rel="noreferrer">
                    <span className="c1-cite-dot" aria-hidden="true">
                      <ShieldCheck />
                    </span>
                    {m.sourceLabel}
                    <span className="c1-sr"> (official source, opens in a new tab)</span>
                  </a>
                ) : (
                  <span className="c1-cite-src">{m.sourceLabel}</span>
                )}
              </span>
            </div>
          </li>
        )
      })}
    </ul>
    </>
  )
}

// --- tile map ---------------------------------------------------------------------------------------------------------

const MAP_STEPS = ['--c1-map-1', '--c1-map-2', '--c1-map-3', '--c1-map-4', '--c1-map-5']

/** Five equal-count bins over the states that have meetings; 0 stays its own grey. */
function binsFor(rows: StateCount[]): number[] {
  const vals = rows.map((r) => r.meetings).filter((v) => v > 0).sort((a, b) => a - b)
  if (vals.length === 0) return []
  return [0.2, 0.4, 0.6, 0.8].map((q) => vals[Math.min(vals.length - 1, Math.floor(q * vals.length))]!)
}

export function StateTileMap({
  rows,
  selected,
  onSelect,
  title,
  sample,
  compact = false,
}: {
  compact?: boolean
  rows: StateCount[]
  selected: string | null
  onSelect: (st: string) => void
  title: string
  sample?: boolean
}) {
  const byCode = new Map(rows.map((r) => [r.state_code, r]))
  const bins = binsFor(rows)
  const step = (v: number) => (v <= 0 ? -1 : bins.filter((b) => v > b).length)
  const min = bins.length ? Math.min(...rows.filter((r) => r.meetings > 0).map((r) => r.meetings)) : 0
  const max = rows.reduce((m, r) => Math.max(m, r.meetings), 0)
  const phone = useMediaQuery('(max-width: 639px)')
  if (phone) {
    // Tiles are too small to tap on a phone: a state picker plus the states with the most meetings.
    const top = [...rows].filter((r) => r.meetings > 0).sort((a, b) => b.meetings - a.meetings).slice(0, 6)
    return (
      <div className="c1-statepick">
        <label className="c1-px-field" style={{ width: '100%' }}>
          <span>State</span>
          <select value={selected ?? ''} onChange={(e) => e.target.value && onSelect(e.target.value)}>
            <option value="">All states</option>
            {TILE_GRID.map(([code]) => code)
              .sort((a, b) => (stateName(a) ?? a).localeCompare(stateName(b) ?? b))
              .map((code) => (
                <option key={code} value={code}>
                  {stateName(code) ?? code} ({(byCode.get(code)?.meetings ?? 0).toLocaleString('en-US')})
                </option>
              ))}
          </select>
        </label>
        {top.length > 0 && (
          <>
            <p className="c1-pills-label" style={{ margin: '12px 0 4px' }}>States with the most meetings, nationwide</p>
            <ol className="c1-statepick-list">
              {top.map((r) => (
                <li key={r.state_code}>
                  <button type="button" aria-pressed={selected === r.state_code} onClick={() => onSelect(r.state_code)}>
                    <span>{r.state ?? stateName(r.state_code) ?? r.state_code}</span>
                    <span className="c1-caption">{r.meetings.toLocaleString('en-US')} meetings</span>
                  </button>
                </li>
              ))}
            </ol>
          </>
        )}
        {sample && <SampleBadge />}
      </div>
    )
  }
  return (
    <figure style={{ margin: 0 }}>
      <figcaption className="c1-sr">{title}. Choose a state to narrow every section on this page to it.</figcaption>
      <div className={`c1-tilemap${compact ? ' is-compact' : ''}`} role="group" aria-label={title}>
        {TILE_GRID.map(([code, r, c]) => {
          const row = byCode.get(code)
          const v = row?.meetings ?? 0
          const s = step(v)
          const bg = s < 0 ? 'var(--c1-map-0)' : `var(${MAP_STEPS[s]})`
          return (
            <button
              key={code}
              type="button"
              className={`c1-tile${s >= 3 ? ' is-dark' : ''}`}
              style={{ gridRow: r + 1, gridColumn: c + 1, background: bg }}
              aria-pressed={selected === code}
              onClick={() => onSelect(code)}
            >
              {/* The accessible name starts with the visible text (WCAG 2.5.3), then spells it out. */}
              {code}
              <small>{v.toLocaleString('en-US')}</small>
              <span className="c1-sr">
                {`, ${row?.state ?? stateName(code) ?? code}, ${v.toLocaleString('en-US')} meeting${v === 1 ? '' : 's'}${sample ? ', sample' : ''}`}
              </span>
            </button>
          )
        })}
      </div>
      <div className="c1-legend" aria-hidden="true">
        <span>Meetings</span>
        <span className="c1-legend-swatches">
          <span style={{ background: 'var(--c1-map-0)' }} />
          {MAP_STEPS.map((v) => (
            <span key={v} style={{ background: `var(${v})` }} />
          ))}
        </span>
        <span>
          none · {min.toLocaleString('en-US')} → {max.toLocaleString('en-US')}
        </span>
        {sample && <SampleBadge />}
      </div>
    </figure>
  )
}

export function PreviewFooter({ asOf }: { asOf?: string | null }) {
  return (
    <footer className="c1-footer">
      <div className="c1-wrap">
        <span>
          <strong style={{ color: 'var(--c1-ink)' }}>CommunityOne</strong> · Your community. Your money. Your voice.
        </span>
        <span>
          Every figure links to the meeting or record it came from.{asOf ? ` Upcoming meetings checked ${fmtDate(asOf)}.` : ''}{' '}
          <Link to="/about" className="c1-nowrap">How we work</Link>
        </span>
      </div>
    </footer>
  )
}
