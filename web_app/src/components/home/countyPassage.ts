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
  const real = items.filter((x) => (x.excerpt ?? '').trim().length > 0)
  // Equally ranked: one with a start time first, so its video plays at the passage (#2727); then newest.
  const untimed = (x: TopicMeeting) => (x.start_seconds == null ? 1 : 0)
  real.sort((a, b) => rank(a) - rank(b) || untimed(a) - untimed(b) || (b.date ?? '').localeCompare(a.date ?? '') || (a.video_id < b.video_id ? -1 : 1))
  return real[0] ?? null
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
