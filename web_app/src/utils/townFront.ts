// What a town's front page leads with (#4204): the records of its newest week with meetings, in the edition's own order.
import type { EditionDetail, EditionLine } from '../api/editions'
import type { NewsResponse } from '../api/news'
import type { UpcomingMeeting } from '../api/townUpcomingMeetings'
import { meetingPageHref, readMeetingHref } from '../lib/meetingHref'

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
