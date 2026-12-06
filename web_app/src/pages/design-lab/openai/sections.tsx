// Sections the three openai concepts share: story figures and cards, upcoming meetings, and the Take part path.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useUpcoming, type StoryFigure } from './data'
import { countLabel, storyHref } from './figures'
import { Marked, SectionHead, Skeleton } from './parts'
import { countedFor, scopeName, scopeQuery, type Scope } from './scope'
import { fmtDate, plural, weekday } from './text'

/** Where the figure was counted, and why it widened when it did. */
export function ScopeLine({ f }: { f: StoryFigure }) {
  return (
    <p className="m-0 text-sm text-stone-600">
      {countedFor(f.shown)}
      {f.states != null && f.def.kind === 'topic' ? `, across ${plural(f.states, 'state')} (counting DC)` : ''}
      {f.askedCount != null && f.asked.city ? (
        <span className="lo-widened ml-0 mt-2 block w-fit">
          {f.asked.city} has {plural(f.askedCount, f.def.kind === 'topic' ? 'meeting' : 'decision')} on this, too few to count alone, so this shows all of {f.shown.stateName}.
        </span>
      ) : null}
    </p>
  )
}

export function Evidence({ f, size = 'md' }: { f: StoryFigure; size?: 'md' | 'lg' }) {
  const e = f.evidence
  if (!e) return <p className="lo-empty m-0">No passage on record to quote for {scopeName(f.shown)} yet.</p>
  return (
    <figure className="lo-quote m-0">
      <blockquote className="m-0">
        <p className={`lo-quote-text m-0 ${size === 'lg' ? 'md:text-2xl' : ''}`}>
          “{e.quote.midStart ? '…' : ''}
          <Marked text={e.quote.text} />”
        </p>
      </blockquote>
      <figcaption className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-stone-600">
        <span>
          {e.speaker ? `${e.speaker}, ` : f.def.kind === 'decisions' ? 'Decision record, ' : 'At a public meeting, '}
          {e.place}
          {e.date ? ` · ${fmtDate(e.date, true)}` : ''}
        </span>
        <a className="lo-cite" href={e.href} target={e.href.startsWith('http') ? '_blank' : undefined} rel="noreferrer">
          {e.sourceLabel}
          <span aria-hidden="true">↗</span>
          {e.href.startsWith('http') && <span className="lo-sr"> (opens in a new tab)</span>}
        </a>
      </figcaption>
    </figure>
  )
}

/** A story card: the count with its plain label and one scope, a clean verbatim quote, and its source. */
export function StoryCard({ f, headingLevel = 3 }: { f: StoryFigure; headingLevel?: 2 | 3 }) {
  const H = headingLevel === 2 ? 'h2' : 'h3'
  const c = countLabel(f)
  return (
    <article className="lo-card lo-card-lift flex h-full flex-col gap-4 p-5" aria-labelledby={`story-${f.def.key}`}>
      <H id={`story-${f.def.key}`} className="lo-eyebrow m-0">
        {f.def.title}
      </H>
      {f.status === 'loading' ? (
        <div className="grid gap-3" aria-busy="true">
          <Skeleton h={40} w="40%" />
          <Skeleton h={16} w="80%" />
          <Skeleton h={64} />
        </div>
      ) : f.status === 'error' || f.count == null ? (
        <p className="lo-empty m-0">This count isn’t available right now.</p>
      ) : (
        <>
          <div>
            <p className="m-0 flex flex-wrap items-baseline gap-x-2">
              <span className="lo-count text-4xl text-stone-900">{c.n}</span>
              <span className="text-lg font-semibold text-stone-800">{c.label}</span>
            </p>
            <div className="mt-1">
              <ScopeLine f={f} />
            </div>
          </div>
          <Evidence f={f} />
          <div className="mt-auto pt-1">
            <Link to={storyHref(f)} className="lo-link text-sm font-semibold">
              {f.def.kind === 'topic' ? `Open the ${f.def.title.toLowerCase()} story` : `See every ${f.def.noun} decision`}
              <span aria-hidden="true"> →</span>
            </Link>
          </div>
        </>
      )}
    </article>
  )
}

/** Upcoming meetings on data centers and Flock cameras with their official source, soonest first. */
export function UpcomingMeetings({ scope, limit = 5, compact = false }: { scope: Scope; limit?: number; compact?: boolean }) {
  const q = useUpcoming(scope)
  const [all, setAll] = useState(false)
  const shown = q.data?.shown
  const rows = q.data?.rows ?? []
  const visible = all ? rows : rows.slice(0, limit)
  return (
    <section id="meetings" aria-labelledby="lo-meetings-h" className="scroll-mt-24">
      <SectionHead
        eyebrow="Coming up"
        title="Meetings you can attend"
        id="lo-meetings-h"
        aside={shown ? <p className="m-0 text-sm text-stone-600">{shown.level === 'national' ? 'Listed nationally' : `Listed for ${scopeName(shown)}`}</p> : null}
      />
      {q.isPending ? (
        <div className="grid gap-3" aria-busy="true">
          <Skeleton h={72} />
          <Skeleton h={72} />
        </div>
      ) : q.isError ? (
        <p className="lo-empty">The meeting calendar isn’t answering right now.</p>
      ) : rows.length === 0 ? (
        <p className="lo-empty">No upcoming meetings on these topics are on record anywhere yet.</p>
      ) : (
        <>
          {shown && shown.level !== scope.level && (
            <p className="lo-widened mb-3 w-fit">
              Nothing on these topics is scheduled in {scopeName(scope)}{shown.level === 'national' && scope.level === 'city' ? ` or elsewhere in ${scope.stateName}` : ''}, so this lists {shown.level === 'national' ? 'meetings nationwide' : `all of ${shown.stateName}`}.
            </p>
          )}
          <p className="m-0 mb-1 text-sm text-stone-600">
            {plural(rows.length, 'upcoming meeting')} on data centers or Flock cameras, soonest first. Each links to its official agenda or
            stream.
          </p>
          <ol className="m-0 list-none p-0">
            {visible.map((r) => {
              const [, mon, day] = r.date.split('-')
              return (
                <li key={r.upcoming_id} className="lo-meeting">
                  <div className="lo-date" aria-hidden="true">
                    <div className="lo-mono text-xs uppercase text-stone-600">{new Date(Date.UTC(2000, Number(mon) - 1, 1)).toLocaleString('en-US', { month: 'short', timeZone: 'UTC' })}</div>
                    <div className="lo-count text-2xl leading-tight">{Number(day)}</div>
                    <div className="lo-mono text-xs text-stone-600">{r.tentative ? 'TBC' : weekday(r.date)}</div>
                  </div>
                  <div className="min-w-0">
                    <p className="m-0 text-sm text-stone-600">
                      <span className="lo-sr">{fmtDate(r.date, true)}, </span>
                      {[r.jurisdiction_name, r.state_code].filter(Boolean).join(', ')}
                      {r.time ? ` · ${r.time}` : ''} · <span className="font-semibold text-stone-700">{r.topic}</span>
                      {r.tentative ? ' · Date to be confirmed' : ''}
                    </p>
                    <h3 className="m-0 mt-0.5 text-base font-semibold leading-snug text-stone-900">{r.body_name && r.title && !r.title.includes(r.body_name) ? `${r.body_name}: ${r.title}` : (r.title ?? r.body_name ?? 'Public meeting')}</h3>
                    {!compact && r.why && (
                      <p className="m-0 mt-1 text-sm text-stone-700">
                        <span className="text-stone-600">Last time{r.prior_meeting_date ? ` (${fmtDate(r.prior_meeting_date, true)})` : ''}: </span>“{r.why.midStart ? '…' : ''}
                        <Marked text={r.why.text} />”
                      </p>
                    )}
                    <div className="mt-2 flex flex-wrap gap-2">
                      {r.source_url ? (
                        <a className="lo-cite" href={r.source_url} target="_blank" rel="noreferrer">
                          Official {(r.source_label ?? 'source').toLowerCase().replace(/^official\s+/, '')} <span aria-hidden="true">↗</span>
                          <span className="lo-sr"> (opens in a new tab)</span>
                        </a>
                      ) : (
                        <span className="text-sm text-stone-600">No official link on record</span>
                      )}
                      {!compact && r.prior_url && (
                        <a className="lo-cite" href={r.prior_url} target="_blank" rel="noreferrer">
                          Last discussion <span aria-hidden="true">↗</span>
                          <span className="lo-sr"> (opens in a new tab)</span>
                        </a>
                      )}
                    </div>
                  </div>
                </li>
              )
            })}
          </ol>
          {rows.length > limit && (
            <button type="button" className="lo-btn lo-btn-quiet lo-btn-sm mt-2" aria-expanded={all} onClick={() => setAll((x) => !x)}>
              {all ? 'Show fewer' : `Show all ${rows.length}`}
            </button>
          )}
          <p className="mt-3 text-xs text-stone-600">The calendar has no map location for upcoming meetings yet, so they’re listed here rather than mapped.</p>
        </>
      )}
    </section>
  )
}

/** Attend, follow, see the numbers: three ways to take part, each to a real page. */
export function TakePart({ scope, numbersHref }: { scope: Scope; numbersHref: string }) {
  const up = useUpcoming(scope)
  const n = up.data?.rows.length ?? null
  const where = up.data?.shown ? (up.data.shown.level === 'national' ? ' nationwide' : ` in ${scopeName(up.data.shown)}`) : ''
  const place = scopeName(scope)
  const items = [
    {
      title: 'Attend a meeting',
      body: n ? `${plural(n, 'upcoming meeting')}${where} on data centers or Flock cameras, each with its official agenda or stream.` : 'See which meetings are coming up, with their official agendas.',
      href: '#meetings',
      cta: 'See the meetings',
      internal: false,
    },
    {
      title: 'Follow a topic',
      body: `Pick a topic to see where it came up near ${place} and what people said, in their own words.`,
      href: `/stories/license-plate-readers${scopeQuery(scope)}`,
      cta: 'Flock cameras',
      more: { href: `/stories/data-centers${scopeQuery(scope)}`, cta: 'Data centers' },
      internal: true,
    },
    {
      title: 'See the numbers',
      body: `Income, housing, population and more for ${place}, from the Census, next to its neighbors.`,
      href: numbersHref,
      cta: 'Open the place explorer',
      internal: true,
    },
  ]
  return (
    <section id="take-part" aria-labelledby="lo-take-h" className="scroll-mt-24">
      <SectionHead eyebrow="Take part" title="Three ways to get involved" id="lo-take-h" />
      <ul className="m-0 grid list-none gap-4 p-0 md:grid-cols-3">
        {items.map((it, i) => (
          <li key={it.title} className="lo-card flex flex-col gap-2 p-5">
            <span className="lo-cite-n self-start" aria-hidden="true">
              {i + 1}
            </span>
            <h3 className="m-0 text-lg font-bold">{it.title}</h3>
            <p className="m-0 text-stone-700">{it.body}</p>
            <div className="mt-auto pt-2">
              {it.internal ? (
                <span className="flex flex-wrap gap-2">
                  <Link to={it.href} className="lo-btn lo-btn-quiet lo-btn-sm">
                    {it.cta} <span aria-hidden="true">→</span>
                  </Link>
                  {'more' in it && it.more && (
                    <Link to={it.more.href} className="lo-btn lo-btn-quiet lo-btn-sm">
                      {it.more.cta} <span aria-hidden="true">→</span>
                    </Link>
                  )}
                </span>
              ) : (
                <a href={it.href} className="lo-btn lo-btn-quiet lo-btn-sm">
                  {it.cta} <span aria-hidden="true">↓</span>
                </a>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
