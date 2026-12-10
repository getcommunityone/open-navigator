import { fetchTopicMeetings, type TopicMeeting, type TopicMeetingList, type TopicSide } from '../../api/topics'

/** At most this many of a county's places are asked for its passage (most meetings first). */
export const COUNTY_PASSAGE_PLACES = 4

/**
 * #2593: the names of a county's places to ask for its passage, most meetings first, each once. The county's places are the
 * ones the drilled map already placed in it (by their own county, else by their point), so the card and the colour agree.
 */
export function countyPlaceNames(places: { jurisdiction_name?: string | null; meetings?: number | null }[]): string[] {
  const out: string[] = []
  for (const p of [...places].sort((a, b) => (b.meetings ?? 0) - (a.meetings ?? 0))) {
    const n = (p.jurisdiction_name ?? '').trim()
    if (n && !out.includes(n)) out.push(n)
    if (out.length >= COUNTY_PASSAGE_PLACES) break
  }
  return out
}

const rank = (x: TopicMeeting) =>
  x.public_stance === 'against' || x.public_stance === 'for' || x.public_stance === 'split'
    ? 0
    : x.vote || x.speaker_display_name || (x.commenter_count ?? 0) > 0
      ? 1
      : 2

/**
 * The county's best passage among its places' top ones, in the API's own "people" order (#1293): a meeting where the public
 * took a side, then a vote or a named person, then a passage in passing; within each, one that starts at the quote first, then newest. Never one without a
 * passage; null when there is none (the column then shows no card).
 */
export function bestPassage(items: TopicMeeting[]): TopicMeeting | null {
  return rankedPassages(items)[0] ?? null
}

/** Every real passage, best first (the order `bestPassage` picks from), each meeting once. */
export function rankedPassages(items: TopicMeeting[]): TopicMeeting[] {
  const seen = new Set<string>()
  const real = items.filter((x) => {
    if ((x.excerpt ?? '').trim().length === 0 || seen.has(x.video_id)) return false
    seen.add(x.video_id)
    return true
  })
  // Equally ranked: one with a start time first, so its video plays at the passage (#2727); then newest.
  const untimed = (x: TopicMeeting) => (x.start_seconds == null ? 1 : 0)
  real.sort((a, b) => rank(a) - rank(b) || untimed(a) - untimed(b) || (b.date ?? '').localeCompare(a.date ?? '') || (a.video_id < b.video_id ? -1 : 1))
  return real
}

type Fetcher = (topicId: number, params: Parameters<typeof fetchTopicMeetings>[1]) => Promise<TopicMeetingList>

/** #2593: the county's own passage: each place's top meeting (`/topics/{id}/meetings?city=…&limit=1&sort=people`), the best kept. */
export async function loadCountyPassage(
  topicId: number,
  state: string,
  placeNames: string[],
  reading: { side?: TopicSide; proposition?: string },
  fetcher: Fetcher = fetchTopicMeetings,
): Promise<TopicMeeting | null> {
  if (!placeNames.length) return null
  const lists = await Promise.all(
    placeNames.map((city) =>
      fetcher(topicId, { state, city, limit: 1, sort: 'people', ...(reading.side ? { side: reading.side } : {}), ...(reading.proposition ? { proposition: reading.proposition } : {}) }).catch(() => null),
    ),
  )
  return bestPassage(lists.flatMap((l) => l?.items ?? []))
}

/** #2975: at most this many passages the county card steps through. */
export const COUNTY_PASSAGE_MAX = 5
/** #2975: passages asked per place, so a county with one busy place still has several to step through. */
const COUNTY_PASSAGE_PER_PLACE = 3

/** #2975: the county's passages for the card's Previous and Next: each place's top few, ranked as `bestPassage`, capped. */
export async function loadCountyPassages(
  topicId: number,
  state: string,
  placeNames: string[],
  reading: { side?: TopicSide; proposition?: string },
  fetcher: Fetcher = fetchTopicMeetings,
): Promise<TopicMeeting[]> {
  if (!placeNames.length) return []
  const lists = await Promise.all(
    placeNames.map((city) =>
      fetcher(topicId, { state, city, limit: COUNTY_PASSAGE_PER_PLACE, sort: 'people', ...(reading.side ? { side: reading.side } : {}), ...(reading.proposition ? { proposition: reading.proposition } : {}) }).catch(() => null),
    ),
  )
  return rankedPassages(lists.flatMap((l) => l?.items ?? [])).slice(0, COUNTY_PASSAGE_MAX)
}

/**
 * #2975: the county the card shows. The one the mouse rested on; when the mouse leaves the map (none rested on), the page's
 * slot keeps the last one so the reader can reach the card's buttons. Under the map (no slot) the card follows the hover.
 */
export function stayPutCounty(shown: string | null, rested: string | null, inSlot: boolean): string | null {
  return rested ?? (inSlot ? shown : null)
}
