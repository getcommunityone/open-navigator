// What a town's front page leads with (#4204): the records of its newest week with meetings, in the edition's own order.
import type { EditionDetail, EditionLine } from '../api/editions'
import type { LocalEvent } from '../api/localEvents'
import type { MeetingCard } from '../api/meetings'
import type { NewsResponse } from '../api/news'
import type { UpcomingMeeting } from '../api/townUpcomingMeetings'
import { meetingPageHref, readMeetingHref } from '../lib/meetingHref'
import { isProcedural, outcomeTone } from './decisionOutcome'
import { HIDDEN_ADDRESS } from './hiddenAddress'
import { clockLabel, isWebUrl } from './localEvents'

function byRank(lines: EditionLine[] | undefined): EditionLine[] {
  return [...(lines ?? [])].filter((l) => l.title && l.title.trim()).sort((a, b) => a.rank_in_section - b.rank_in_section)
}

export const normalizeStoryTitle = (title: string | null | undefined): string =>
  (title ?? '').trim().toLowerCase().replace(/\s+/g, ' ')

/** Drop news stories already shown in another section of the same page (#5346). */
export function excludeNewsStories(data: NewsResponse | undefined, ids: Iterable<string>): NewsResponse | undefined {
  if (!data) return data
  const drop = new Set(ids)
  if (drop.size === 0) return data
  const items = data.items.filter((item) => !drop.has(item.news_story_id))
  return items.length === data.items.length ? data : { ...data, items }
}

/** Up to three stories: the week's decisions first, then its meetings. Never repeats a meeting or title (#5346). */
export function topStories(edition: EditionDetail | null | undefined, max = 3): EditionLine[] {
  if (!edition) return []
  const seenTitles = new Set<string>()
  const keepUnique = (lines: EditionLine[], cap: number) => {
    const out: EditionLine[] = []
    for (const l of lines) {
      if (out.length >= cap) break
      const norm = normalizeStoryTitle(l.title)
      if (norm && seenTitles.has(norm)) continue
      if (norm) seenTitles.add(norm)
      out.push(l)
    }
    return out
  }
  const decisions = keepUnique(byRank(edition.sections.decisions), max)
  const used = new Set(decisions.map((l) => videoIdOf(l)).filter(Boolean))
  const meetings = keepUnique(
    byRank(edition.sections.meetings).filter((l) => !used.has(videoIdOf(l))),
    Math.max(0, max - decisions.length),
  )
  return [...decisions, ...meetings]
}

export function videoIdOf(line: Pick<EditionLine, 'source_url'>): string | null {
  const m = /(?:youtube\.com\/watch\?(?:.*&)?v=|youtu\.be\/)([A-Za-z0-9_-]{11})/.exec(line.source_url)
  return m ? m[1]! : null
}

const OPEN_PUBLICA_URL = /^https?:\/\/(?:www\.)?openpublica\.com\/meetings\/([A-Za-z0-9]+)/

/**
 * Our own page for a line, or null when we hold none (#4890, #4893). A headline never links off-site: a decision opens
 * /decisions/:id; a meeting, or the meeting a topic came up in, opens /meetings/openpublica/:id for an Open Publica meeting
 * and /meetings/video/:id for a recording, at the topic's second (?t=). Those pages carry the source links (#3069).
 */
export function storyLink(line: EditionLine): string | null {
  if (line.source_kind === 'decision') return `/decisions/${encodeURIComponent(line.source_id)}`
  if (line.source_kind !== 'meeting' && line.source_kind !== 'topic') return null
  const start = line.start_seconds != null && line.start_seconds > 0 ? Math.floor(line.start_seconds) : null
  const fromUrl = OPEN_PUBLICA_URL.exec(line.source_url ?? '')?.[1]
  const openPublica = line.source_id.startsWith('openpublica:') ? line.source_id : fromUrl ? `openpublica:${fromUrl}` : null
  if (openPublica) return readMeetingHref(openPublica, start)
  return meetingPageHref({ url: line.source_url, startSeconds: start }) ?? null
}

/** Agenda items dated today or later, soonest first. */
export function comingUp(newest: EditionDetail | null | undefined, today: string): EditionLine[] {
  return byRank(newest?.sections.next_week)
    .filter((l) => l.occurred_on != null && l.occurred_on >= today)
    .sort((a, b) => (a.occurred_on! < b.occurred_on! ? -1 : a.occurred_on! > b.occurred_on! ? 1 : 0))
}

/** Said in place of a start time when a meeting notice gives none (release review 2026-12-18): nothing is guessed. */
export const TIME_NOT_POSTED = 'Time not posted'

/** One line of the front page's Coming up: its title, link, day, and the words that follow the day. */
export interface ComingUpItem {
  key: string
  title: string
  href: string | null
  /**
   * The words of the source link (#4912): "View the agenda", "View the meeting notice" when no agenda is posted, or "View
   * the source" when we can't tell which it is.
   */
  hrefLabel: string
  date: string
  /** Shown after the day, in order ("Time not posted", "Council Chamber"); empty pieces are left out. */
  details: string[]
  canceled: boolean
}

/**
 * A town's next meetings, from GET /api/places/{id}/upcoming-meetings (the Meetings tab's list, #4400), dated today or
 * later. Each gives its start time, or "Time not posted", and its room when the notice names one.
 */
export function meetingsComingUp(meetings: UpcomingMeeting[] | undefined, today: string): ComingUpItem[] {
  return (meetings ?? [])
    .filter((m) => m.title && m.date && m.date.slice(0, 10) >= today)
    .map((m) => ({
      key: m.upcoming_meeting_id,
      title: m.title,
      href: m.agenda_url ?? m.source_url ?? null,
      hrefLabel: m.agenda_url ? 'View the agenda' : 'View the meeting notice',
      date: m.date.slice(0, 10),
      details: [m.time ?? (m.tentative ? null : TIME_NOT_POSTED), m.tentative ? 'date expected, not yet posted' : null, m.location ?? null].filter(
        (d): d is string => Boolean(d),
      ),
      canceled: m.canceled ?? false,
    }))
}

/** A county edition's agenda items (comingUp), each naming the place it comes from. */
export function linesComingUp(lines: EditionLine[]): ComingUpItem[] {
  return lines.map((l) => ({
    key: l.weekly_edition_item_id,
    title: l.title ?? '',
    href: l.source_url,
    // An edition's agenda line may link an agenda or a meeting notice; we can't tell which (#4893).
    hrefLabel: 'View the source',
    date: l.occurred_on ?? '',
    details: l.from_name ? [l.from_name] : [],
    canceled: false,
  }))
}

/** The week whose meetings lead the page, and the newest week (its agenda items are what comes next). */
export function frontWeeks(editions: { week_start: string; is_quiet: boolean }[]): { lead?: string; newest?: string } {
  return { lead: editions.find((e) => !e.is_quiet)?.week_start, newest: editions[0]?.week_start }
}

export function localIsoDate(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/** "City Council - Dec 08, 2026" without its date, when that is the date the card shows under it. */
export function cardTitle(line: Pick<EditionLine, 'title' | 'occurred_on'>): string {
  const title = line.title ?? ''
  const end = /\s*[-–—|,]\s*([A-Z][a-z]{2,8}\.? \d{1,2}, \d{4})$/.exec(title)
  if (!end || end.index === 0) return title
  const at = new Date(`${end[1]!.replace('.', '')} 12:00 UTC`)
  return !Number.isNaN(at.getTime()) && at.toISOString().slice(0, 10) === line.occurred_on ? title.slice(0, end.index) : title
}

/** The newest weeks with meetings, newest first: the ones Top stories can show (#4395). */
export function storyWeeks(editions: { week_start: string; is_quiet: boolean }[], max = 3): string[] {
  return editions.filter((e) => !e.is_quiet).slice(0, max).map((e) => e.week_start)
}

/** "This week", "Last week", "2 weeks ago" or "3 weeks ago" for a week starting on a Monday; null when it is older. */
export function weekAgo(weekStart: string, today: string): string | null {
  const day = (iso: string) => Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1, Number(iso.slice(8, 10)))
  const t = day(today)
  const monday = t - ((new Date(t).getUTCDay() + 6) % 7) * 86400000
  const weeks = Math.round((monday - day(weekStart)) / (7 * 86400000))
  if (weeks === 0) return 'This week'
  if (weeks === 1) return 'Last week'
  if (weeks === 2 || weeks === 3) return `${weeks} weeks ago`
  return null
}

/**
 * The marks the API leaves in words about a private person (besides `HIDDEN_ADDRESS`): a surname cut to its letter after a title
 * ("Mr. E."), or a name cut to "First L." ("Pat E. asked"). "Martin L. King" is a whole name, so a letter with a name after it
 * isn't one, unless what follows starts a new sentence ("…by Pat E. The board…").
 */
const PRIVATE_PERSON =
  /\b(?:Mr|Mrs|Ms|Miss|Dr)\.? [A-Z]\.|\b[A-Z][a-z]+ [A-Z]\.(?!\s+(?!(?:The|A|An|It|He|She|They|This|That|These|There|No|After|In|On|One|Two|Three|All|Staff|Council|Commissioners?|Board|Members?|Residents?|Neighbors?)\b)[A-Z][a-z])/

/** Whether a meeting's card would lead with a decision about a private person or their home. */
export function aboutPrivatePerson(m: MeetingCard): boolean {
  const d = m.lead_decision
  return [d?.decision_statement ?? '', d?.decision_headline ?? ''].some((text) => HIDDEN_ADDRESS.test(text) || PRIVATE_PERSON.test(text))
}

/**
 * The meetings that lead a town's front page (#5542): the newest ones, each by the one decision its card leads with. Left
 * out: a decision with no result (a briefing), a vote that only runs the meeting, and one about a private person or their
 * home, which is on the record but isn't the town's front page news.
 */
export function justDecided(meetings: readonly MeetingCard[] | undefined, max = 2): MeetingCard[] {
  return (meetings ?? [])
    .filter((m) => {
      const d = m.analyzed === false ? null : m.lead_decision
      if (!d?.decision_headline || isProcedural(d.decision_headline)) return false
      return outcomeTone(d.outcome) !== 'neutral' && !aboutPrivatePerson(m)
    })
    .slice(0, max)
}

const daysBetween = (from: string, to: string) => Math.round((Date.parse(`${to.slice(0, 10)}T12:00:00Z`) - Date.parse(`${from.slice(0, 10)}T12:00:00Z`)) / 86400000)

/** "Just decided" only while it is: a town whose newest decision is over a month old says "Latest decisions". */
export function justDecidedTitle(newest: string | null | undefined, today: string): string {
  return newest && daysBetween(newest, today) <= 31 ? 'Just decided' : 'Latest decisions'
}

/** One line of a town's next few days: a public meeting or an event. */
export interface NextUpItem extends ComingUpItem {
  kind: 'meeting' | 'event'
  /** Whose listing it is, when it has to be credited (Ticketmaster, #4556). */
  credit: 'ticketmaster' | null
}

/**
 * A town's public meetings and events in one list by date, soonest first; on one day the meetings come first. An event that
 * began before today is left out: its first day is past, and the Events tab shows how long it runs.
 */
export function nextUp(meetings: readonly ComingUpItem[], events: readonly LocalEvent[] | undefined, today: string): NextUpItem[] {
  const ours: NextUpItem[] = meetings.map((m) => ({ ...m, kind: 'meeting', credit: null }))
  const theirs: NextUpItem[] = (events ?? [])
    .filter((e) => e.event_date >= today)
    .map((e) => ({
      key: e.local_event_id,
      title: e.title,
      href: isWebUrl(e.source_url) ? e.source_url : null,
      hrefLabel: 'View the event',
      date: e.event_date.slice(0, 10),
      details: [e.start_time ? clockLabel(e.start_time) : null, e.location ?? e.host_name].filter((d): d is string => Boolean(d)),
      canceled: false,
      kind: 'event',
      credit: e.host_kind === 'ticketmaster' ? 'ticketmaster' : null,
    }))
  return [...ours, ...theirs].sort((a, b) => a.date.localeCompare(b.date) || Number(a.kind === 'event') - Number(b.kind === 'event'))
}

/**
 * The rows the list opens with: the soonest `first`, except that when the town has both meetings and events at least two of
 * each are there. Five meetings on one evening would otherwise push every event out of sight.
 */
export function nextUpFirst(items: readonly NextUpItem[], first = 5): NextUpItem[] {
  const of = (kind: NextUpItem['kind']) => items.filter((m) => m.kind === kind)
  const [meetings, events] = [of('meeting'), of('event')]
  const soonest = items.slice(0, first)
  const shown = (kind: NextUpItem['kind']) => soonest.filter((m) => m.kind === kind).length
  const least = (list: readonly NextUpItem[]) => Math.min(2, list.length)
  const m = Math.min(Math.max(shown('meeting'), least(meetings)), first - least(events))
  const keep = new Set([...meetings.slice(0, m), ...events.slice(0, first - m)])
  return items.filter((x) => keep.has(x))
}
