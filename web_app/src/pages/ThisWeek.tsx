import NewsletterSignup from '../components/NewsletterSignup'
import DateBadge from '../components/DateBadge'
import WeekMeetingDecisions from '../components/thisWeek/WeekMeetingDecisions'
import { Fragment } from 'react'
import { Link, Navigate, useParams, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchEdition, fetchEditionList } from '../api/editions'
import type { EditionDetail, EditionLine, EditionSectionKey, EditionSummary } from '../api/editions'
import { usePlaceEvents } from '../hooks/usePlaceEvents'
import { usePlaceNews, usePlacePublicSafetyNews } from '../hooks/usePlaceNews'
import { highlightSnippet } from '../lib/highlight'
import { clockLabel, isWebUrl } from '../utils/localEvents'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import { NEWSLETTER_NAME, newsletterTitle } from '../utils/newsletter'
import { OPEN_FIND_TOWN_EVENT } from '../utils/nextSteps'
import { PLAIN_NAMES } from '../utils/plainNames'
import { townPath } from '../utils/townPaths'
import { storyLink } from '../utils/townFront'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import { newsDate } from '../components/stance/NewsBlock'
import PageSkeleton from '../components/loading/PageSkeleton'
import './ThisWeek.css'

/**
 * Our Town Weekly, "Our Town Weekly · <place>" (#4213; #3514, design: web_docs/docs/development/weekly-edition-design.md).
 *
 *   /this-week/:jurisdictionId              the latest edition
 *   /this-week/:jurisdictionId/:weekStart   one week, with previous and next links and the archive
 *   /this-week/:jurisdictionId/archive      every past week, newest first (#4130)
 *   /this-week?state=&city=                 the header's saved place (it has no id): resolved, then redirected; with
 *                                           &view=archive, to its archive
 *
 * Reads GET /api/editions and GET /api/editions/{jurisdiction_id}/{week_start}. Every line is copied from a record and
 * links to it; a missing piece is said to be missing ("No agenda posted yet"), never filled in. The page title names
 * the place and the week (web_app/CLAUDE.md, scope label matches the filter). Topic lines are plain counts ("came up in
 * 2 meetings"), never trends (CLAUDE.md, Trends Are Shares).
 *
 * Not every week has an edition (#3518): before the launch week only weeks with a recorded meeting do, so previous and
 * next name the week they go to when it isn't the adjacent one. An edition lists its 10 most-discussed topics and says
 * how many there were in all (topic_count).
 */

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

function parseIsoDate(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(Date.UTC(y!, (m ?? 1) - 1, d ?? 1))
}

/** "7–13 December 2026"; "30 November – 6 December 2026"; "29 December 2025 – 4 January 2026". */
export function weekLabel(weekStart: string): string {
  return rangeLabel(weekStart, isoDay(new Date(parseIsoDate(weekStart).getTime() + 6 * 86400000)))
}

/** "18–20 December 2026"; "30 November – 6 December 2026": a range of days, written the way weekLabel writes a week. */
export function rangeLabel(from: string, to: string): string {
  const a = parseIsoDate(from)
  const b = parseIsoDate(to)
  const [ad, am, ay] = [a.getUTCDate(), a.getUTCMonth(), a.getUTCFullYear()]
  const [bd, bm, by] = [b.getUTCDate(), b.getUTCMonth(), b.getUTCFullYear()]
  if (ay !== by) return `${ad} ${MONTHS[am]} ${ay} – ${bd} ${MONTHS[bm]} ${by}`
  if (am !== bm) return `${ad} ${MONTHS[am]} – ${bd} ${MONTHS[bm]} ${by}`
  if (ad === bd) return `${ad} ${MONTHS[am]} ${ay}`
  return `${ad}–${bd} ${MONTHS[am]} ${ay}`
}

function isoDay(d: Date): string {
  return d.toISOString().slice(0, 10)
}

/**
 * The title of an edition's Coming up section (#4441, release review 2026-12-18): the week after the edition's week,
 * starting from the reader's today when part of it has passed ("Coming up 18–20 December 2026"). Once the whole week
 * has passed only undated lines can be left, so it reads plain "Coming up".
 */
export function comingUpTitle(weekStart: string, today: string): string {
  const start = new Date(parseIsoDate(weekStart).getTime() + 7 * 86400000)
  const end = new Date(start.getTime() + 6 * 86400000)
  const from = today > isoDay(start) ? today : isoDay(start)
  if (from > isoDay(end)) return 'Coming up'
  return `Coming up ${rangeLabel(from, isoDay(end))}`
}

/** "3 December 2026" */
export function dayLabel(iso: string | null | undefined): string | null {
  if (!iso) return null
  const d = parseIsoDate(iso)
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`
}

/**
 * The text of a previous or next link: "← Previous week" when it goes to the adjacent week, otherwise the week it goes
 * to ("← Previous edition: 14–20 September 2026"), because weeks with no edition are skipped (#3518).
 */
export function otherWeekLabel(current: string, target: string, direction: 'previous' | 'next'): string {
  const days = Math.abs(parseIsoDate(target).getTime() - parseIsoDate(current).getTime()) / 86400000
  if (direction === 'previous') return days === 7 ? '← Previous week' : `← Previous edition: ${weekLabel(target)}`
  return days === 7 ? 'Next week →' : `Next edition: ${weekLabel(target)} →`
}

function plural(n: number, one: string, many = `${one}s`): string {
  return `${n.toLocaleString()} ${n === 1 ? one : many}`
}

/** Lines in display order, grouped by the government each came from (a county roll-up names each one). */
export function groupByGovernment(lines: EditionLine[]): { id: string; name: string; lines: EditionLine[] }[] {
  const groups: { id: string; name: string; lines: EditionLine[] }[] = []
  const index = new Map<string, EditionLine[]>()
  for (const line of [...lines].sort((x, y) => x.rank_in_section - y.rank_in_section)) {
    let bucket = index.get(line.from_jurisdiction_id)
    if (!bucket) {
      bucket = []
      index.set(line.from_jurisdiction_id, bucket)
      groups.push({ id: line.from_jurisdiction_id, name: line.from_name ?? line.from_jurisdiction_id, lines: bucket })
    }
    bucket.push(line)
  }
  return groups
}

/** A line's headline: our own page when we hold one, else plain words; never the source site (#4893). */
function Headline({ line, fallback, className = 'font-semibold text-gray-900' }: { line: EditionLine; fallback: string; className?: string }) {
  const to = storyLink(line)
  const text = line.title ?? fallback
  return to ? (
    <Link to={to} className={`${className} hover:underline`}>
      {text}
    </Link>
  ) : (
    <span className={className}>{text}</span>
  )
}

function DecisionLine({ line, lead = false }: { line: EditionLine; lead?: boolean }) {
  const votes =
    line.votes_yes != null || line.votes_no != null ? `Yes ${line.votes_yes ?? '—'} · No ${line.votes_no ?? '—'}` : null
  const meta = [line.body_name, line.outcome, votes, dayLabel(line.occurred_on)].filter(Boolean).join(' · ')
  return (
    <li className={lead ? 'otw-lead' : 'py-3'}>
      {lead && <p className="otw-section__kicker mb-1">Lead Decision</p>}
      <Headline line={line} fallback="Decision" className={lead ? 'otw-lead__title block' : 'otw-serif block text-[15px] font-bold leading-snug text-gray-900'} />
      {line.summary && (
        <p className={lead ? 'otw-lead__summary mt-2' : 'mt-1 text-sm leading-relaxed text-gray-700'}>
          {line.summary}
        </p>
      )}
      {meta && <p className="mt-1.5 text-xs font-medium text-stone-600">{meta}</p>}
    </li>
  )
}

/**
 * The line under the week (#5243). The decision count covers only the meetings we have read, so a week with every recording
 * still unread says so: "17 meetings recorded · decisions not read yet", never "0 decisions found". A decision not yet
 * matched to a town is missing from `decision_count` while its meeting line still counts it, so the line shows the
 * meetings' own total then: one page, one number (#5103).
 */
// eslint-disable-next-line react-refresh/only-export-components
export function countsLine(
  e: { meeting_count: number; decision_count: number; pending_analysis_count: number },
  meetingLines: { decision_count?: number | null }[] = [],
  listedDecisions?: number,
): string {
  const recorded = `${plural(e.meeting_count, 'meeting')} recorded`
  const known = listedDecisions ?? (e.decision_count || decisionsInMeetings(meetingLines))
  if (listedDecisions === 0 && (e.decision_count > 0 || decisionsInMeetings(meetingLines) > 0)) {
    return recorded
  }
  if (known === 0 && e.pending_analysis_count >= e.meeting_count) return `${recorded} · decisions not read yet`
  return `${recorded} · ${plural(known, 'decision')} found`
}

function decisionsInMeetings(lines: { decision_count?: number | null }[]): number {
  return lines.reduce((sum, l) => sum + (l.decision_count ?? 0), 0)
}

// eslint-disable-next-line react-refresh/only-export-components
export function noDecisionsText(
  e: { meeting_count: number; pending_analysis_count: number },
  meetingLines: { decision_count?: number | null }[] = [],
): string {
  if (decisionsInMeetings(meetingLines) > 0) return 'These decisions aren’t listed here yet. Open a meeting to read them.'
  if (e.pending_analysis_count >= e.meeting_count) return 'We haven’t read these recordings for decisions yet.'
  return e.pending_analysis_count > 0
    ? 'No decisions found in the meetings we have read so far.'
    : "No decisions found in this week's meetings."
}

function MeetingLine({ line }: { line: EditionLine }) {
  const decisions =
    line.decision_count == null ? 'Still being analysed' : plural(line.decision_count, 'decision')
  return (
    <li className="py-3">
      <div className="flex gap-3">
        <DateBadge date={line.occurred_on} />
        <div className="min-w-0">
          <Headline line={line} fallback="Meeting recording" />
          <p className="mt-1 text-xs text-stone-600">{['Recording', decisions].join(' · ')}</p>
        </div>
      </div>
    </li>
  )
}

function TopicLine({ line }: { line: EditionLine }) {
  const to = storyLink(line)
  const title = to && !line.summary ? (
    <Link to={to} className="otw-serif font-bold text-gray-900 hover:underline">
      {line.title}
    </Link>
  ) : (
    <span className="otw-serif font-bold">{line.title}</span>
  )
  return (
    <li className="py-3">
      <p className="text-[15px] leading-snug text-gray-900">
        {title} came up in {plural(line.meeting_count ?? 1, 'meeting')}
      </p>
      {line.summary && <p className="mt-1 text-sm leading-relaxed text-gray-700">{highlightSnippet(line.summary)}</p>}
      {to && line.summary && (
        <Link to={to} className="mt-1 inline-block text-xs font-semibold text-[#1d6b5f] hover:underline">
          Hear it in the meeting →
        </Link>
      )}
    </li>
  )
}

function UpcomingLine({ line }: { line: EditionLine }) {
  return (
    <li className="flex gap-3 py-2.5">
      <DateBadge date={line.occurred_on} />
      <div className="min-w-0">
      <p className="font-semibold text-gray-900">{line.title ?? 'Agenda item'}</p>
      {line.summary && <p className="mt-1 text-sm text-gray-700">{highlightSnippet(line.summary)}</p>}
      <p className="mt-1 text-xs text-stone-600">{[line.start_time ?? 'Time not posted', line.location ?? line.body_name].filter(Boolean).join(' · ')}</p>
      {/* We hold no page for an upcoming item, so its source is a link of its own, named as the source (#4893). It may be an
          agenda or a meeting notice, so it says only that it is the source. */}
      {line.source_url && (
        <a href={line.source_url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-block text-xs font-medium text-[#1d6b5f] hover:underline">
          View the source
        </a>
      )}
      </div>
    </li>
  )
}

function Line({ line, lead = false }: { line: EditionLine; lead?: boolean }) {
  if (line.source_kind === 'decision') return <DecisionLine line={line} lead={lead} />
  if (line.source_kind === 'meeting') return <MeetingLine line={line} />
  if (line.source_kind === 'topic') return <TopicLine line={line} />
  return <UpcomingLine line={line} />
}

function Section({
  title,
  kicker,
  lines,
  rollup,
  empty,
  testId,
  note = null,
  twoCol = false,
  leadFirst = false,
  compact = false,
}: {
  title: string
  kicker?: string
  lines: EditionLine[]
  rollup: boolean
  empty: string | null
  testId: string
  note?: string | null
  twoCol?: boolean
  leadFirst?: boolean
  compact?: boolean
}) {
  if (lines.length === 0 && empty == null) return null
  const sorted = [...lines].sort((x, y) => x.rank_in_section - y.rank_in_section)
  const useLead = leadFirst && !rollup && sorted.length > 0 && sorted[0]!.source_kind === 'decision'
  const leadLine = useLead ? sorted[0]! : null
  const restLines = useLead ? sorted.slice(1) : sorted

  return (
    <section className={compact ? 'otw-rail-section' : 'otw-section'} data-testid={testId}>
      <div className={compact ? 'mb-2 flex flex-wrap items-baseline justify-between gap-2' : 'otw-section__head'}>
        <h2 className={compact ? 'otw-rail-section__title' : 'otw-section__title'}>{title}</h2>
        {kicker && !compact && <span className="otw-section__kicker">{kicker}</span>}
      </div>
      {note && lines.length > 0 && (
        <p className="mb-2 text-sm text-stone-600" data-testid={`${testId}-note`}>
          {note}
        </p>
      )}
      {lines.length === 0 ? (
        <p className="text-sm italic text-stone-600">{empty}</p>
      ) : rollup ? (
        groupByGovernment(lines).map((g) => (
          <Fragment key={g.id}>
            <h3 className="mt-3 border-b border-stone-200 pb-1 text-xs font-bold tracking-wider text-stone-700" data-testid="government">
              {g.name}
            </h3>
            <ul className="divide-y divide-stone-200/80">
              {g.lines.map((l) => (
                <Line key={l.weekly_edition_item_id} line={l} />
              ))}
            </ul>
          </Fragment>
        ))
      ) : (
        <>
          {leadLine && (
            <ul className="list-none">
              <Line line={leadLine} lead />
            </ul>
          )}
          {restLines.length > 0 && (
            <ul className={twoCol ? 'grid gap-x-6 divide-y divide-stone-200/80 sm:grid-cols-2 sm:divide-y-0' : 'divide-y divide-stone-200/80'}>
              {restLines.map((l) => (
                <Line key={l.weekly_edition_item_id} line={l} />
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  )
}

/** Local newsroom headlines about this town, pulled from the site's existing news feed (#4219). */
function LocalNewsRail({ jurisdictionId, shortPlace }: { jurisdictionId: string; shortPlace: string }) {
  const { data } = usePlaceNews(jurisdictionId)
  if (!data || data.items.length === 0) return null
  const items = data.items.slice(0, 5)
  return (
    <section className="otw-rail-section" aria-labelledby="otw-local-news" data-testid="otw-local-news">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="otw-local-news" className="otw-rail-section__title">
          {shortPlace} in the News
        </h2>
        <Link to={townPath(jurisdictionId, 'news')} className="text-xs font-semibold text-[#1d6b5f] hover:underline">
          {data.total > items.length ? `All ${data.total.toLocaleString()} →` : 'More →'}
        </Link>
      </div>
      <ul className="divide-y divide-stone-200/80">
        {items.map((n) => (
          <li key={n.news_story_id} className="py-2.5">
            <p className="text-[11px] font-semibold tracking-wide text-[#1d6b5f]">
              {[n.publisher, newsDate(n.story_at, n.story_at_precision)].filter(Boolean).join(' · ')}
            </p>
            <h3 className="otw-serif mt-0.5 text-sm font-bold leading-snug text-gray-900">
              {n.url_kind === 'search' ? (
                n.title
              ) : (
                <a href={n.url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                  {n.title}
                </a>
              )}
            </h3>
            {n.url_kind === 'search' && (
              <a href={n.url} target="_blank" rel="noopener noreferrer" className="mt-0.5 inline-block text-xs font-semibold text-[#1d6b5f] underline">
                Search for this story
              </a>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Community calendar: upcoming local events from the site's existing events feed (#4223). */
function EventsRail({ jurisdictionId, shortPlace }: { jurisdictionId: string; shortPlace: string }) {
  const { data } = usePlaceEvents(jurisdictionId)
  if (!data || data.events.length === 0) return null
  const events = data.events.slice(0, 5)
  return (
    <section className="otw-rail-section" aria-labelledby="otw-events" data-testid="otw-events">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="otw-events" className="otw-rail-section__title">
          Community Calendar
        </h2>
        <Link to={townPath(jurisdictionId, 'events')} className="text-xs font-semibold text-[#1d6b5f] hover:underline">
          {data.total > events.length ? `All ${data.total.toLocaleString()} →` : 'All events →'}
        </Link>
      </div>
      <ul className="divide-y divide-stone-200/80">
        {events.map((e) => {
          const d = parseIsoDate(e.event_date.slice(0, 10))
          const month = MONTHS[d.getUTCMonth()]?.slice(0, 3) ?? ''
          const day = String(d.getUTCDate()).padStart(2, '0')
          const where = [e.location ?? e.host_name, e.start_time ? clockLabel(e.start_time) : null].filter(Boolean).join(' · ')
          return (
            <li key={e.local_event_id} className="flex gap-3 py-2.5">
              <time className="otw-event-date" dateTime={e.event_date.slice(0, 10)}>
                <span className="otw-event-date__month">{month}</span>
                <span className="otw-event-date__day">{day}</span>
              </time>
              <div className="min-w-0 flex-1">
                <h3 className="otw-serif text-sm font-bold leading-snug text-gray-900">
                  {isWebUrl(e.source_url) ? (
                    <a href={e.source_url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                      {e.title}
                    </a>
                  ) : (
                    e.title
                  )}
                </h3>
                {where && <p className="mt-0.5 text-xs text-stone-600">{where}</p>}
              </div>
            </li>
          )
        })}
      </ul>
      {events.some((e) => e.host_kind === 'ticketmaster') && (
        <p className="mt-2 text-[11px] text-stone-500">Some shows at public venues in {shortPlace} are listed from Ticketmaster.</p>
      )}
    </section>
  )
}

/** Public-safety news briefs when available for this town (#5009). */
function PublicSafetyRail({ jurisdictionId }: { jurisdictionId: string }) {
  const { data } = usePlacePublicSafetyNews(jurisdictionId)
  if (!data || data.items.length === 0) return null
  const items = data.items.slice(0, 3)
  return (
    <section className="otw-rail-section" aria-labelledby="otw-public-safety" data-testid="otw-public-safety">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="otw-public-safety" className="otw-rail-section__title">
          Public Safety Briefs
        </h2>
        <Link to={townPath(jurisdictionId, 'public-safety')} className="text-xs font-semibold text-[#1d6b5f] hover:underline">
          More →
        </Link>
      </div>
      <ul className="divide-y divide-stone-200/80">
        {items.map((n) => (
          <li key={n.news_story_id} className="py-2">
            <h3 className="otw-serif text-sm font-bold leading-snug text-gray-900">
              {n.url_kind === 'search' ? (
                n.title
              ) : (
                <a href={n.url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                  {n.title}
                </a>
              )}
            </h3>
            <p className="mt-0.5 text-[11px] text-stone-600">
              {[n.publisher, newsDate(n.story_at, n.story_at_precision)].filter(Boolean).join(' · ')}
            </p>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Classic newspaper index pointing readers to every desk of the town's pages. */
function SectionsDesk({ jurisdictionId, shortPlace }: { jurisdictionId: string; shortPlace: string }) {
  const links = [
    { label: 'Front Page', to: townPath(jurisdictionId) },
    { label: 'Government', to: townPath(jurisdictionId, 'government') },
    { label: 'Schools', to: townPath(jurisdictionId, 'schools') },
    { label: 'Public Safety', to: townPath(jurisdictionId, 'public-safety') },
    { label: 'Community', to: townPath(jurisdictionId, 'community') },
    { label: 'Events', to: townPath(jurisdictionId, 'events') },
    { label: 'Local News', to: townPath(jurisdictionId, 'news') },
    { label: 'Meetings', to: townPath(jurisdictionId, 'meetings') },
    { label: PLAIN_NAMES.taxes, to: townPath(jurisdictionId, 'money') },
  ]
  return (
    <section className="otw-rail-section" aria-labelledby="otw-desk">
      <h2 id="otw-desk" className="otw-rail-section__title mb-2">
        Inside {shortPlace}
      </h2>
      <ul className="grid grid-cols-2 gap-x-3 gap-y-1.5 text-sm">
        {links.map((item) => (
          <li key={item.label}>
            <Link to={item.to} className="text-[#1d6b5f] hover:underline">
              {item.label}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Past editions by year, then by month (#4412), in the order given (newest first). The month is the one its week starts in. */
export function groupArchive(editions: EditionSummary[]): { year: string; months: { month: string; weeks: EditionSummary[] }[] }[] {
  const years: { year: string; months: { month: string; weeks: EditionSummary[] }[] }[] = []
  for (const e of editions) {
    const y = e.week_start.slice(0, 4)
    const m = MONTHS[Number(e.week_start.slice(5, 7)) - 1] ?? e.week_start.slice(5, 7)
    let year = years[years.length - 1]
    if (!year || year.year !== y) years.push((year = { year: y, months: [] }))
    const month = year.months[year.months.length - 1]
    if (month && month.month === m) month.weeks.push(e)
    else year.months.push({ month: m, weeks: [e] })
  }
  return years
}

function Archive({ jurisdictionId, editions, current = null, title = 'Archive' }: { jurisdictionId: string; editions: EditionSummary[]; current?: string | null; title?: string }) {
  if (editions.length === 0) return null
  return (
    <section className="otw-section" data-testid="archive">
      <div className="otw-section__head">
        <h2 className="otw-section__title">{title}</h2>
        <span className="otw-section__kicker">Back Issues</span>
      </div>
      {groupArchive(editions).map(({ year, months }) => (
        <details key={year} open={year === (current ?? editions[0]!.week_start).slice(0, 4)} className="mb-2">
          <summary className="otw-serif cursor-pointer font-bold text-stone-800">{year}</summary>
          {months.map(({ month, weeks }) => (
            <div key={month} className="mt-2">
              <h3 className="text-xs font-bold tracking-wider text-stone-600">{month}</h3>
              <ul className="mt-1 grid gap-1 sm:grid-cols-2 lg:grid-cols-3">
                {weeks.map((w) => (
                  <li key={w.week_start} className="text-sm">
                    {w.week_start === current ? (
                      <span className="font-semibold text-gray-900">{weekLabel(w.week_start)}</span>
                    ) : (
                      <Link to={`/this-week/${encodeURIComponent(jurisdictionId)}/${w.week_start}`} className="text-[#1d6b5f] hover:underline">
                        {weekLabel(w.week_start)}
                      </Link>
                    )}{' '}
                    <span className="text-stone-500">{w.is_quiet ? '· no meetings' : `· ${plural(w.meeting_count, 'meeting')}`}</span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </details>
      ))}
    </section>
  )
}

function Shell({ children, wide = false }: { children: React.ReactNode; wide?: boolean }) {
  return (
    <div className="min-h-screen page-bg">
      <div className={`mx-auto px-4 py-8 sm:px-6 ${wide ? 'max-w-5xl' : 'max-w-3xl'}`}>{children}</div>
    </div>
  )
}

function Message({ children, testId }: { children: React.ReactNode; testId?: string }) {
  return (
    <Shell>
      <div className="otw-paper rounded-sm p-10 text-center text-stone-600" data-testid={testId}>
        <h1 className="otw-serif mb-2 text-2xl font-bold text-gray-900">{NEWSLETTER_NAME}</h1>
        {children}
      </div>
    </Shell>
  )
}

/** Get this town's weekly email, on the edition itself and on its archive (#4251). */
function GetByEmail({ jurisdictionId, place }: { jurisdictionId: string; place: string }) {
  return (
    <section className="otw-subscribe" aria-labelledby="get-by-email" data-testid="get-by-email">
      <p className="otw-section__kicker mb-1">Home Delivery · Free Weekly Email</p>
      <h2 id="get-by-email" className="otw-serif mb-3 text-lg font-bold text-gray-900">Get {NEWSLETTER_NAME} · {place} every Monday</h2>
      <NewsletterSignup jurisdictionId={jurisdictionId} placeName={place} showEditionLink={false} />
    </section>
  )
}

/** The reader's own calendar date as YYYY-MM-DD (local, not UTC), so "today" matches their wall clock (#4441). */
function localToday(): string {
  const n = new Date()
  const pad = (v: number) => String(v).padStart(2, '0')
  return `${n.getFullYear()}-${pad(n.getMonth() + 1)}-${pad(n.getDate())}`
}

export function EditionView({ edition, archive, today }: { edition: EditionDetail; archive: EditionSummary[]; today?: string }) {
  const id = edition.jurisdiction_id
  const rollup = edition.edition_kind === 'county_rollup'
  const label = weekLabel(edition.week_start)
  const place = edition.display_name
  const shortPlace = place.split(',')[0] ?? place
  const s = edition.sections
  const section = (key: EditionSectionKey) => s[key] ?? []
  // "Coming up" names the dates it covers and drops days that have passed since the edition was published (#4441).
  const readerToday = today ?? localToday()
  const nextWeekAll = section('next_week')
  const nextWeekLines = nextWeekAll.filter((l) => !l.occurred_on || l.occurred_on >= readerToday)
  const nextWeekTitle = comingUpTitle(edition.week_start, readerToday)
  // Every line has passed: point to the town's Meetings tab, which lists the meetings ahead, instead of an empty section.
  const allPassed = nextWeekAll.length > 0 && nextWeekLines.length === 0
  const comingUp = allPassed ? (
    <p className="mb-6 text-sm" data-testid="next_week-later">
      <Link to={townPath(id, 'meetings')} className="font-semibold text-[#1d6b5f] hover:underline">
        See the next meetings in {shortPlace} →
      </Link>
    </p>
  ) : (
    <Section title={nextWeekTitle} lines={nextWeekLines} rollup={rollup} empty="No agenda posted yet." testId="next_week" compact />
  )
  const topicLines = section('topics').length
  const topicNote =
    edition.topic_count > topicLines
      ? `The ${topicLines.toLocaleString()} most-discussed of ${plural(edition.topic_count, 'topic')} that came up.`
      : null

  return (
    <Shell wide>
      <article className="otw-paper px-5 py-6 sm:px-8 sm:py-8">
        <header className="otw-masthead mb-8">
          <p className="otw-masthead__kicker">
            {rollup ? 'County edition · The county and every place in it' : 'Community Weekly Edition · Public Record'}
          </p>
          <h1 className="otw-masthead__title">{newsletterTitle(place)}</h1>
          <div className="otw-masthead__rule">
            <span className="font-semibold text-stone-900" data-testid="edition-week">{label}</span>
            {edition.is_quiet ? (
              <span data-testid="quiet">No meetings were recorded in {shortPlace} this week.</span>
            ) : (
              <span data-testid="counts">{countsLine(edition, section('meetings'), section('decisions').length)}</span>
            )}
            <span>{edition.is_live ? 'This week so far' : 'Weekly edition'}</span>
          </div>
          {edition.pending_analysis_count > 0 && edition.pending_analysis_count < edition.meeting_count && (
            <p className="mt-2 text-xs italic text-stone-600">
              {edition.pending_analysis_count === 1
                ? '1 meeting is still being analysed'
                : `${edition.pending_analysis_count.toLocaleString()} meetings are still being analysed`}
            </p>
          )}
          <nav className="mt-3 flex flex-wrap items-center justify-center gap-x-5 gap-y-1 text-sm" aria-label="Other weeks">
            {edition.previous_week_start ? (
              <Link to={`/this-week/${encodeURIComponent(id)}/${edition.previous_week_start}`} className="font-medium text-[#1d6b5f] hover:underline">
                {otherWeekLabel(edition.week_start, edition.previous_week_start, 'previous')}
              </Link>
            ) : null}
            {edition.next_week_start ? (
              <Link to={`/this-week/${encodeURIComponent(id)}/${edition.next_week_start}`} className="font-medium text-[#1d6b5f] hover:underline">
                {otherWeekLabel(edition.week_start, edition.next_week_start, 'next')}
              </Link>
            ) : null}
            <Link to={`/jurisdiction/${encodeURIComponent(id)}/meetings`} className="text-stone-600 hover:underline">
              {shortPlace} meetings and documents
            </Link>
          </nav>
        </header>

        <div className="grid gap-8 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <div className="min-w-0">
            {edition.is_quiet ? (
              <>
                <section className="otw-section">
                  <div className="otw-section__head">
                    <h2 className="otw-section__title">A Quiet Week at City Hall</h2>
                    <span className="otw-section__kicker">This Edition</span>
                  </div>
                  <p className="otw-lead__summary">
                    No meetings were recorded in {shortPlace} during {label}. Check the local news, community calendar, and upcoming meetings in the right column.
                  </p>
                  {edition.last_meeting_week_start && (
                    <p className="mt-3 text-sm" data-testid="last-meeting-week">
                      <Link to={`/this-week/${encodeURIComponent(id)}/${edition.last_meeting_week_start}`} className="font-semibold text-[#1d6b5f] hover:underline">
                        The last week with meetings: {weekLabel(edition.last_meeting_week_start)} →
                      </Link>
                    </p>
                  )}
                </section>
                <Section
                  title="Analysed since last week"
                  kicker="Late to Press"
                  lines={section('analysed_since')}
                  rollup={rollup}
                  empty={null}
                  testId="analysed_since"
                />
              </>
            ) : (
              <>
                <Section
                  title="Decisions made"
                  kicker="Front Page"
                  lines={section('decisions')}
                  rollup={rollup}
                  empty={null}
                  testId="decisions"
                  leadFirst
                  twoCol
                />
                {!rollup && section('decisions').length === 0 && <WeekMeetingDecisions meetings={section('meetings')} />}
                <Section
                  title="Meetings held"
                  kicker="Public Record"
                  lines={section('meetings')}
                  rollup={rollup}
                  empty="No recording link for this week's meetings."
                  testId="meetings"
                  twoCol
                />
                {/* An empty topics section is hidden: the counts line already says what was recorded (release review 2026-12-18). */}
                <Section
                  title="What came up"
                  kicker="Around the Chamber"
                  lines={section('topics')}
                  rollup={rollup}
                  empty={null}
                  testId="topics"
                  note={topicNote}
                  twoCol
                />
                <Section
                  title="Analysed since last week"
                  kicker="Late to Press"
                  lines={section('analysed_since')}
                  rollup={rollup}
                  empty={null}
                  testId="analysed_since"
                />
              </>
            )}
          </div>

          <aside className="otw-rail min-w-0" aria-label="Around town">
            {comingUp}
            <LocalNewsRail jurisdictionId={id} shortPlace={shortPlace} />
            <EventsRail jurisdictionId={id} shortPlace={shortPlace} />
            <PublicSafetyRail jurisdictionId={id} />
            <SectionsDesk jurisdictionId={id} shortPlace={shortPlace} />
          </aside>
        </div>

        {/* #4251: the reader has just read one, so this is where to ask. */}
        <GetByEmail jurisdictionId={id} place={shortPlace} />
        <Archive jurisdictionId={id} editions={archive} current={edition.week_start} />
        <p className="otw-neutral" data-testid="neutral-line">{NEUTRAL_LINE}</p>
      </article>
    </Shell>
  )
}

/** Opens the header's place picker. */
function PickPlaceButton({ label }: { label: string }) {
  return (
    <button
      type="button"
      className="mt-4 rounded-full bg-[#1d6b5f] px-5 py-2 font-semibold text-white hover:bg-[#17564c]"
      onClick={() => window.dispatchEvent(new Event(OPEN_FIND_TOWN_EVENT))}
    >
      {label}
    </button>
  )
}

/** Every past newsletter of one place, newest first (#4130, owner: "an archive of past weekly newsletters"). */
function PastNewsletters({ jurisdictionId }: { jurisdictionId: string }) {
  const list = useQuery({
    queryKey: ['editions', 'list', jurisdictionId],
    queryFn: () => fetchEditionList({ jurisdictionId }),
  })
  const place = list.data?.display_name
  useDocumentTitle(place ? `Past newsletters · ${place}` : 'Past newsletters')
  if (list.isError) return <Message>We couldn't load the past newsletters. Please try again.</Message>
  if (!list.data) return <Shell><PageSkeleton what="the past newsletters" /></Shell>
  if (list.data.editions.length === 0) {
    return (
      <Message testId="empty">
        <p>No {NEWSLETTER_NAME} for {place ?? 'this place'} yet.</p>
        <PickPlaceButton label="Pick another place" />
      </Message>
    )
  }
  return (
    <Shell wide>
      <article className="otw-paper px-5 py-6 sm:px-8 sm:py-8">
        <header className="otw-masthead mb-8">
          <p className="otw-masthead__kicker">Back Issues · Complete Archive</p>
          <h1 className="otw-masthead__title">Past newsletters · {place ?? 'this place'}</h1>
          <div className="otw-masthead__rule justify-center">
            <span>Newest first</span>
            <Link to={`/this-week/${encodeURIComponent(jurisdictionId)}`} className="font-semibold text-[#1d6b5f] hover:underline">
              Read the latest →
            </Link>
          </div>
        </header>
        <GetByEmail jurisdictionId={jurisdictionId} place={(place ?? 'this place').split(',')[0] ?? 'this place'} />
        <Archive jurisdictionId={jurisdictionId} editions={list.data.editions} title="All newsletters" />
        <p className="otw-neutral" data-testid="neutral-line">{NEUTRAL_LINE}</p>
      </article>
    </Shell>
  )
}

function ResolveSavedPlace() {
  const [params] = useSearchParams()
  const state = (params.get('state') ?? '').trim().toUpperCase()
  const city = (params.get('city') ?? '').trim()
  const ok = state.length === 2 && city.length > 0
  const archive = params.get('view') === 'archive'
  const { data, isLoading, isError } = useQuery({
    queryKey: ['editions', 'resolve', state, city],
    queryFn: () => fetchEditionList({ state, city }),
    enabled: ok,
  })
  useDocumentTitle(newsletterTitle(ok ? `${city}, ${state}` : null))
  if (!ok) {
    return (
      <Message testId="empty">
        <p>Pick a place to {archive ? 'see its past newsletters' : `read ${NEWSLETTER_NAME}`}.</p>
        <PickPlaceButton label="Pick a place" />
      </Message>
    )
  }
  if (isLoading) return <Shell><PageSkeleton what="this week's newsletter" /></Shell>
  if (isError) return <Message>We couldn't load this place's editions. Please try again.</Message>
  if (data?.jurisdiction_id) return <Navigate to={`/this-week/${encodeURIComponent(data.jurisdiction_id)}${archive ? '/archive' : ''}`} replace />
  return (
    <Message testId="empty">
      No {NEWSLETTER_NAME} for {city}, {state} yet: {data?.reason ?? 'no editions yet for this place'}.
    </Message>
  )
}

/** The title names the place and the week shown (web_app/CLAUDE.md: the label matches the scope). */
export function editionTitle(place: string | null | undefined, weekStart: string | null | undefined): string {
  return place && weekStart ? `${newsletterTitle(place)} · ${weekLabel(weekStart)}` : newsletterTitle(place)
}

function PlaceEditions({ jurisdictionId, weekStart }: { jurisdictionId: string; weekStart?: string }) {
  const list = useQuery({
    queryKey: ['editions', 'list', jurisdictionId],
    queryFn: () => fetchEditionList({ jurisdictionId }),
  })
  const week = weekStart ?? list.data?.editions[0]?.week_start
  const edition = useQuery({
    queryKey: ['editions', 'edition', jurisdictionId, week],
    queryFn: () => fetchEdition(jurisdictionId, week!),
    enabled: Boolean(week),
  })
  const listName = list.data?.display_name
  useDocumentTitle(
    edition.data ? editionTitle(edition.data.display_name, edition.data.week_start) : editionTitle(listName, weekStart),
  )

  if (list.isError || edition.isError) return <Message>We couldn't load this edition. Please try again.</Message>
  if (list.isLoading || (week && edition.isLoading)) return <Shell><PageSkeleton what="this week's edition" /></Shell>
  if (list.data && list.data.editions.length === 0) {
    return (
      <Message testId="empty">
        No {NEWSLETTER_NAME} for {listName ?? jurisdictionId} yet: {list.data.reason ?? 'no editions yet for this place'}.
      </Message>
    )
  }
  if (edition.data === null) {
    return (
      <Message testId="no-week">
        No edition for {listName ?? jurisdictionId} in the week of {weekStart ? weekLabel(weekStart) : 'that date'}.{' '}
        <Link to={`/this-week/${encodeURIComponent(jurisdictionId)}`} className="text-[#1d6b5f] hover:underline">
          See the latest edition
        </Link>
      </Message>
    )
  }
  if (!edition.data) return <Shell><PageSkeleton what="this week's edition" /></Shell>
  return <EditionView edition={edition.data} archive={list.data?.editions ?? []} />
}

export default function ThisWeek() {
  const { jurisdictionId, weekStart } = useParams<{ jurisdictionId?: string; weekStart?: string }>()
  if (jurisdictionId && weekStart === 'archive') return <PastNewsletters jurisdictionId={jurisdictionId} />
  return jurisdictionId ? <PlaceEditions jurisdictionId={jurisdictionId} weekStart={weekStart} /> : <ResolveSavedPlace />
}
