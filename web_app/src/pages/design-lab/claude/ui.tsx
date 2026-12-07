import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { geocode, upcomingQuote, useUpcoming, type GeocodeHit, type LabStory, type UpcomingItem } from './data'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { scopeQuery, type LabScope } from './scope'
import { fmtDate, fmtInt, placeName } from './text'
import './lab.css'

export const LAB = '/design-lab/claude'

/** A cleaned passage with its matched words marked: React elements, never raw HTML. */
export function Marked({ html }: { html: string }) {
  return (
    <>
      {html.split(/(<mark>[^<]*<\/mark>)/).map((seg, i) =>
        seg.startsWith('<mark>') ? (
          <mark key={i} className="c1-mark">
            {seg.slice(6, -7)}
          </mark>
        ) : (
          <span key={i}>{seg}</span>
        ),
      )}
    </>
  )
}

const NAV = [
  { to: '/browse-topics', label: 'Topics' },
  { to: '/search?types=meetings', label: 'Meetings' },
  { to: '/data-explorer/map/us/2024/median_household_income', label: 'Data explorer' },
  { to: '/about', label: 'About' },
]
const CONCEPTS = [
  { id: 'search', label: 'Search first' },
  { id: 'map', label: 'Map first' },
  { id: 'stories', label: 'Story first' },
]

/** Brand bar with the site's sections; on a phone they fold into a menu. A thin lab ribbon names the concept. */
export function LabHeader({ concept, scope }: { concept: 'search' | 'map' | 'stories'; scope: LabScope }) {
  const [open, setOpen] = useState(false)
  const menuId = useId()
  const btn = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false)
        btn.current?.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])
  const q = scopeQuery(scope)
  return (
    <header className="c1-header">
      <div className="c1-ribbon">
        <span>Design lab concept · not the live site</span>
        <nav aria-label="Lab concepts" className="c1-ribbon-nav">
          {CONCEPTS.map((c) => (
            <Link key={c.id} to={`${LAB}/${c.id}${q}`} aria-current={c.id === concept ? 'page' : undefined}>
              {c.label}
            </Link>
          ))}
        </nav>
      </div>
      <div className="c1-bar">
        <Link to={`${LAB}/${concept}${q}`} className="c1-brand" aria-label="CommunityOne home">
          <img src="/communityone_logo_64.png" alt="" width={28} height={28} />
          <span>CommunityOne</span>
        </Link>
        <nav aria-label="Main" className="c1-nav">
          {NAV.map((n) => (
            <Link key={n.to} to={n.to}>
              {n.label}
            </Link>
          ))}
        </nav>
        <button ref={btn} type="button" className="c1-menu-btn" aria-expanded={open} aria-controls={menuId} onClick={() => setOpen((o) => !o)}>
          <span aria-hidden="true" className="c1-burger" />
          {open ? 'Close' : 'Menu'}
        </button>
      </div>
      <nav id={menuId} aria-label="Main" className="c1-sheet" hidden={!open}>
        {NAV.map((n) => (
          <Link key={n.to} to={n.to} onClick={() => setOpen(false)}>
            {n.label}
          </Link>
        ))}
      </nav>
    </header>
  )
}

export function LabFooter() {
  return (
    <footer className="c1-footer">
      <div className="c1-wrap">
        <p>
          Every figure on this page is counted from public meeting recordings, decision records and the U.S. Census Bureau’s
          American Community Survey. Quotes are the record’s own words; filler such as “um” is removed. Residents who spoke are
          named only as “First L.”.
        </p>
        <p className="c1-footer-meta">
          CommunityOne design lab · concept by Claude Opus 5.5 · <a href="https://github.com/getcommunityone/open-navigator/issues/2114">#2114</a>
        </p>
      </div>
    </footer>
  )
}

/**
 * Address or city → `?state=&city=`. The text goes once to the site's geocoder and is never saved, logged by this page or
 * put in the link; only the state and city are.
 */
export function AddressSearch({
  onPlace,
  size = 'lg',
  label = 'Your address or city',
  placeholder = 'e.g. 2201 University Blvd, Tuscaloosa',
  cta = 'Find my area',
}: {
  onPlace: (hit: GeocodeHit) => void
  size?: 'lg' | 'md'
  label?: string
  placeholder?: string
  cta?: string
}) {
  const id = useId()
  const [text, setText] = useState('')
  const [state, setState] = useState<'idle' | 'busy' | 'none' | 'error'>('idle')
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    const q = text.trim()
    if (!q) return
    setState('busy')
    try {
      const hit = await geocode(q)
      if (!hit) {
        setState('none')
        return
      }
      setText('')
      setState('idle')
      onPlace(hit)
    } catch {
      setState('error')
    }
  }
  return (
    <form className={`c1-search c1-search-${size}`} onSubmit={submit} role="search">
      <label htmlFor={id} className="c1-search-label">
        {label}
      </label>
      <div className="c1-search-row">
        <svg aria-hidden="true" viewBox="0 0 20 20" className="c1-search-icon">
          <path d="M10 2a6 6 0 0 0-6 6c0 4.4 6 10 6 10s6-5.6 6-10a6 6 0 0 0-6-6Zm0 8.2A2.2 2.2 0 1 1 10 5.8a2.2 2.2 0 0 1 0 4.4Z" fill="currentColor" />
        </svg>
        <input
          id={id}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={placeholder}
          autoComplete="street-address"
          aria-describedby={`${id}-note ${id}-status`}
        />
        <button type="submit" disabled={state === 'busy'}>
          {state === 'busy' ? 'Finding…' : cta}
        </button>
      </div>
      <p id={`${id}-note`} className="c1-search-note">
        <svg aria-hidden="true" viewBox="0 0 16 16" width="12" height="12">
          <path d="M8 1 2.5 3.2v4.1c0 3.4 2.3 6.3 5.5 7.7 3.2-1.4 5.5-4.3 5.5-7.7V3.2L8 1Z" fill="currentColor" />
        </svg>
        Used once to find your area, then discarded. Not stored, and not put in the link.
      </p>
      <p id={`${id}-status`} className="c1-search-status" role="status">
        {state === 'none' ? 'We couldn’t place that in the United States. Try a city and state, like “Tuscaloosa, AL”.' : state === 'error' ? 'The address lookup isn’t answering right now. Try again in a moment.' : ''}
      </p>
    </form>
  )
}

/** The scope in effect, with one-click broadening up the hierarchy (city → state → National). */
export function ScopeBar({ scope, onPlace, note }: { scope: LabScope; onPlace: (state: string | null, city: string | null) => void; note?: ReactNode }) {
  return (
    <div className="c1-scope" aria-live="polite">
      <span className="c1-scope-chip">
        <svg aria-hidden="true" viewBox="0 0 20 20" width="14" height="14">
          <path d="M10 2a6 6 0 0 0-6 6c0 4.4 6 10 6 10s6-5.6 6-10a6 6 0 0 0-6-6Zm0 8.2A2.2 2.2 0 1 1 10 5.8a2.2 2.2 0 0 1 0 4.4Z" fill="currentColor" />
        </svg>
        <span className="c1-sr">Showing </span>
        {scope.label}
      </span>
      {scope.level === 'city' && (
        <button type="button" className="c1-scope-up" onClick={() => onPlace(scope.stateCode, null)}>
          All of {scope.stateName}
        </button>
      )}
      {scope.level !== 'national' && (
        <button type="button" className="c1-scope-up" onClick={() => onPlace(null, null)}>
          National
        </button>
      )}
      {note ? <span className="c1-scope-note">{note}</span> : null}
    </div>
  )
}

export interface Pill {
  id: string
  label: string
  count?: number | null
}

/** One compact row of topics; scrolls sideways on a phone instead of wrapping. */
export function TopicPills({ pills, active, onPick, label = 'Topics' }: { pills: Pill[]; active?: string | null; onPick: (id: string) => void; label?: string }) {
  return (
    <div className="c1-pills" role="group" aria-label={label}>
      {pills.map((p) => (
        <button key={p.id} type="button" className="c1-pill" aria-pressed={p.id === active} onClick={() => onPick(p.id)}>
          {p.label}
        </button>
      ))}
      <Link className="c1-pill is-more" to="/browse-topics">
        More topics <span aria-hidden="true">→</span>
      </Link>
    </div>
  )
}

/** Every state in one list: the map's own targets are small on a phone. */
export function StatePicker({ scope, onPick, label = 'Pick a state' }: { scope: LabScope; onPick: (code: string | null) => void; label?: string }) {
  const id = useId()
  const states = Object.entries(STATE_CODE_TO_NAME).sort((a, b) => a[1].localeCompare(b[1]))
  return (
    <div className="c1-field c1-state-pick">
      <label htmlFor={id}>{label}</label>
      <select id={id} value={scope.stateCode ?? ''} onChange={(e) => onPick(e.target.value || null)}>
        <option value="">All states</option>
        {states.map(([code, name]) => (
          <option key={code} value={code}>
            {name}
          </option>
        ))}
      </select>
    </div>
  )
}

/** A numbered source chip that opens the record. */
export function Cite({ n, href, label, internal }: { n: number; href: string; label: string; internal?: boolean }) {
  const body = (
    <>
      <span aria-hidden="true">{n}</span>
      <span className="c1-sr">Source {n}: {label}</span>
    </>
  )
  return internal ? (
    <Link className="c1-cite" to={href} title={label}>
      {body}
    </Link>
  ) : (
    <a className="c1-cite" href={href} title={label} target="_blank" rel="noreferrer">
      {body}
    </a>
  )
}

export function SourceLink({ href, internal, children }: { href: string; internal?: boolean; children: ReactNode }) {
  return internal ? (
    <Link to={href} className="c1-src">
      {children} <span aria-hidden="true">→</span>
    </Link>
  ) : (
    <a href={href} className="c1-src" target="_blank" rel="noreferrer">
      {children} <span aria-hidden="true">↗</span>
      <span className="c1-sr"> (opens in a new tab)</span>
    </a>
  )
}

/** "Tuscaloosa, AL · Mar 31, 2026 · Rob D., Resident" */
export function QuoteCite({ q }: { q: NonNullable<LabStory['quote']> }) {
  const who = q.speaker ? [q.speaker, q.role].filter(Boolean).join(', ') : null
  return (
    <p className="c1-quote-cite">
      {[who, q.place, fmtDate(q.date)].filter(Boolean).join(' · ')}
    </p>
  )
}

/** The figure's own scope, said plainly; wider than the page's when the place had too little on record. */
export function FigureScope({ story }: { story: LabStory }) {
  return story.widened ? (
    <p className="c1-fig-scope is-wider">
      <span className="c1-dot" aria-hidden="true" />
      {story.widened}
    </p>
  ) : (
    <p className="c1-fig-scope">{story.shown.label === 'National' ? 'Across the United States' : story.shown.label}</p>
  )
}

export function StoryCard({ story, variant = 'card', cite, onPick, pickLabel }: { story: LabStory; variant?: 'card' | 'lead' | 'row'; cite?: number; onPick?: () => void; pickLabel?: string }) {
  const { def, status, count, quote } = story
  return (
    <article className={`c1-story is-${variant}`} aria-busy={status === 'loading' || undefined}>
      <p className="c1-eyebrow">{def.label}</p>
      {status === 'loading' ? (
        <div className="c1-skel" aria-hidden="true">
          <span style={{ width: '40%' }} />
          <span />
          <span style={{ width: '80%' }} />
        </div>
      ) : status === 'error' ? (
        <p className="c1-empty">This story couldn’t be loaded right now.</p>
      ) : (
        <>
          <h3 className="c1-story-figure">
            {story.atLeast ? <span className="c1-num-floor">At least</span> : null}
            <span className="c1-num">{count == null ? '—' : fmtInt(count)}</span> <span className="c1-num-label">{story.countLabel}</span>
          </h3>
          <FigureScope story={story} />
          {quote ? (
            <figure className="c1-quote">
              <blockquote>
                <p>
                  “<Marked html={quote.html} />”
                </p>
              </blockquote>
              <figcaption>
                <QuoteCite q={quote} />
                {quote.href ? (
                  cite ? (
                    <Cite n={cite} href={quote.href} label={`${quote.hrefLabel}, ${quote.place}`} internal={quote.internal} />
                  ) : (
                    <SourceLink href={quote.href} internal={quote.internal}>
                      {quote.hrefLabel}
                    </SourceLink>
                  )
                ) : null}
              </figcaption>
            </figure>
          ) : count ? (
            <p className="c1-empty">No passage from {story.shown.place} reads cleanly enough to quote yet.</p>
          ) : (
            <p className="c1-empty">Nothing on record for {story.shown.place} yet.</p>
          )}
          {onPick ? (
            <button type="button" className="c1-btn is-quiet c1-story-pick" onClick={onPick}>
              {pickLabel}
            </button>
          ) : null}
          <Link className="c1-story-more" to={story.href}>
            {def.kind === 'meetings' ? `Open the ${def.label.toLowerCase()} story` : `See the ${def.label.toLowerCase()} decisions`} <span aria-hidden="true">→</span>
          </Link>
        </>
      )}
    </article>
  )
}

function DateBlock({ iso }: { iso: string }) {
  const d = new Date(`${iso}T12:00:00`)
  return (
    <time dateTime={iso} className="c1-date">
      <span>{d.toLocaleDateString('en-US', { month: 'short' })}</span>
      <strong>{d.getDate()}</strong>
      <span>{d.toLocaleDateString('en-US', { weekday: 'short' })}</span>
    </time>
  )
}

function MeetingRow({ m, showQuote }: { m: UpcomingItem; showQuote: boolean }) {
  const quote = showQuote ? upcomingQuote(m) : null
  const where = [placeName(m.jurisdiction_name), m.state_code].filter(Boolean).join(', ')
  return (
    <li className="c1-meeting">
      <DateBlock iso={m.date} />
      <div className="c1-meeting-body">
        <p className="c1-meeting-where">
          {where}
          {m.body_name ? <span> · {m.body_name}</span> : null}
          {m.topics.map((t) => (
            <span key={t} className="c1-tag">
              {t}
            </span>
          ))}
          {m.tentative ? <span className="c1-tag is-soft">Date not final</span> : null}
        </p>
        <p className="c1-meeting-title">{m.title ?? 'Meeting'}</p>
        {quote ? (
          <p className="c1-meeting-quote">
            Last time: “<Marked html={quote} />”
          </p>
        ) : null}
      </div>
      {m.source_url ? (
        <a className="c1-meeting-src" href={m.source_url} target="_blank" rel="noreferrer">
          {m.source_label ?? 'Official notice'} <span aria-hidden="true">↗</span>
          <span className="c1-sr"> for {where}, opens in a new tab</span>
        </a>
      ) : null}
    </li>
  )
}

/** Upcoming meetings on the tracked topics, soonest first, each with its official source. */
export function MeetingRows({ scope, limit = 5, showQuote = true, headingLevel = 2, id = 'meetings' }: { scope: LabScope; limit?: number; showQuote?: boolean; headingLevel?: 2 | 3; id?: string }) {
  const up = useUpcoming(scope)
  const H = headingLevel === 2 ? 'h2' : 'h3'
  const shown = up.data?.shown
  const wider = shown && shown.level !== scope.level
  return (
    <section className="c1-meetings" aria-labelledby={`${id}-h`} id={id}>
      <div className="c1-section-head">
        <H id={`${id}-h`} className="c1-h2">
          Coming up
        </H>
        <p className="c1-section-sub">
          Meetings on data centers and Flock cameras{shown ? ` · ${shown.label === 'National' ? 'across the United States' : shown.label}` : ''}
        </p>
      </div>
      {wider ? (
        <p className="c1-fig-scope is-wider">
          <span className="c1-dot" aria-hidden="true" />
          Nothing scheduled in {scope.place} yet, so these are {shown!.level === 'national' ? 'from across the country' : `from all of ${shown!.label}`}.
        </p>
      ) : null}
      {up.isPending ? (
        <div className="c1-skel" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>
      ) : up.isError ? (
        <p className="c1-empty">Upcoming meetings couldn’t be loaded right now.</p>
      ) : !up.data?.items.length ? (
        <p className="c1-empty">No upcoming meetings on these topics are on record yet.</p>
      ) : (
        <ol className="c1-meeting-list">
          {up.data.items.slice(0, limit).map((m) => (
            <MeetingRow key={m.upcoming_id} m={m} showQuote={showQuote} />
          ))}
        </ol>
      )}
    </section>
  )
}

/** Attend, follow, see the numbers: three real next steps for the scope in effect. */
export function TakePart({ scope, variant = 'band' }: { scope: LabScope; variant?: 'band' | 'stack' }) {
  const up = useUpcoming(scope)
  const next = up.data?.items[0]
  const q = scopeQuery(scope)
  return (
    <section className={`c1-takepart is-${variant}`} aria-labelledby="takepart-h">
      <h2 id="takepart-h" className="c1-h2">
        Take part
      </h2>
      <ol className="c1-steps">
        <li>
          <p className="c1-step-n">1</p>
          <h3>Attend a meeting</h3>
          {up.isPending ? (
            <p>Finding the next meeting…</p>
          ) : next ? (
            <p>
              {up.data && up.data.shown.level !== scope.level ? `Nothing is scheduled in ${scope.place} yet. The nearest on record: ` : 'Next: '}
              {placeName(next.jurisdiction_name)}, {next.state_code}, {fmtDate(next.date, { weekday: 'long', month: 'long', day: 'numeric' })}. Public comment is usually open
              to anyone.
            </p>
          ) : (
            <p>No meeting on these topics is scheduled near you yet. Your council’s calendar lists every public meeting.</p>
          )}
          {next?.source_url ? (
            <a className="c1-btn" href={next.source_url} target="_blank" rel="noreferrer">
              See the meeting <span aria-hidden="true">↗</span>
              <span className="c1-sr"> (opens in a new tab)</span>
            </a>
          ) : (
            <a className="c1-btn" href="#meetings">
              See what’s coming up
            </a>
          )}
        </li>
        <li>
          <p className="c1-step-n">2</p>
          <h3>Follow a topic</h3>
          <p>Each topic’s story page is rebuilt from new meeting records as they arrive. Bookmark the one you care about.</p>
          <Link className="c1-btn is-quiet" to={`/stories/data-centers${q}`}>
            Data centers story
          </Link>
          <Link className="c1-btn is-quiet" to={`/stories/license-plate-readers${q}`}>
            Flock cameras story
          </Link>
        </li>
        <li>
          <p className="c1-step-n">3</p>
          <h3>See the numbers</h3>
          <p>Income, rent, home values and more for {scope.place}, ranked against its neighbours, from the Census.</p>
          <Link className="c1-btn is-quiet" to={`${LAB}/map${scopeQuery(scope, { view: 'numbers' })}`}>
            Facts about {scope.level === 'national' ? 'your place' : scope.place}
          </Link>
        </li>
      </ol>
    </section>
  )
}