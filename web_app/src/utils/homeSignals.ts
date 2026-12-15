// The home strip's ballot measure, news and location cards (#2484): their lines, from the API's real counts only.
// A count the source does not have at the asked grain is never made up; the line names the grain it does have.
import type { AlprCameraStates } from '../api/alprCameras'
import type { DataCenterSitesResponse } from '../api/dataCenters'
import type { NewsResponse } from '../api/news'
import type { TopicBallotMeasuresResponse } from '../api/topicBallotMeasures'

const fmt = (n: number) => n.toLocaleString('en-US')

/** "2 passed · 1 on the ballot next" from the measures' real statuses; a missing result is said as missing. */
export function ballotCardLine(d: TopicBallotMeasuresResponse | undefined, subject: string, label: string): string {
  if (!d || !d.available || d.total <= 0) return `No statewide measures on ${subject} in ${d?.state ?? label}.`
  const c = d.counts
  const parts = [
    c.passed ? `${fmt(c.passed)} passed` : '',
    c.failed ? `${fmt(c.failed)} failed` : '',
    c.upcoming ? `${fmt(c.upcoming)} on the ballot next` : '',
  ].filter(Boolean)
  if (parts.length === 0) return 'Results not loaded yet.'
  return parts.join(' · ')
}

const DATE = new Intl.DateTimeFormat('en-US', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })

/** The newest story's publisher and date. `total` is the API's real count before its limit, not the list length. */
/** #2674: news isn't tagged for this topic anywhere yet, so its 0 is not a real "no news". */
export function newsNotTracked(d: NewsResponse | undefined): boolean {
  return !!d && d.total <= 0 && d.topic_tracked === false
}

export function newsCardLine(d: NewsResponse | undefined, subject: string, label: string): string {
  if (newsNotTracked(d)) return 'Not tracked for this topic yet.'
  if (!d || d.total <= 0) return `No news stories on ${subject} for ${label} yet.`
  const dated = d.items.filter((i) => i.story_at).sort((a, b) => (b.story_at as string).localeCompare(a.story_at as string))
  const newest = dated[0] ?? d.items[0]
  if (!newest) return `${d.total === 1 ? 'Story' : 'Stories'} on ${subject}.`
  const day = newest.story_at && !Number.isNaN(Date.parse(newest.story_at)) ? DATE.format(new Date(newest.story_at)) : null
  // #3199: a date counted back from a pasted "3 days ago" is approximate.
  const when = day && newest.story_at_precision === 'about' ? `about ${day}` : day
  const who = [newest.publisher, when].filter(Boolean).join(' · ')
  return who ? `Newest: ${who}` : `${d.total === 1 ? 'Story' : 'Stories'} on ${subject}.`
}

export type LocationKind = 'cameras' | 'sites'

/** Only two topics have a location source. */
export function locationKind(topic: string): LocationKind | null {
  return topic === 'license-plate-readers' ? 'cameras' : topic === 'data-centers' ? 'sites' : null
}

/** Sites still on the list: planned, being built, operating or status not published (not cancelled or dropped). */
export function activeSiteCount(d: DataCenterSitesResponse): number {
  const c = d.counts
  if (!c) return 0
  return (c.planned ?? 0) + (c.under_construction ?? 0) + (c.operating ?? 0) + (c.status_not_published ?? 0)
}

/**
 * The location card's number and line. Both sources count by state, not city, so a city in scope shows the state's
 * count and says so, naming the state.
 */
export function locationCardLine(
  kind: 'cameras',
  data: AlprCameraStates | undefined,
  stateCode: string | null,
  city: string | null,
  label: string,
): { value: number | null; line: string }
export function locationCardLine(
  kind: 'sites',
  data: DataCenterSitesResponse | undefined,
  stateCode: string | null,
  city: string | null,
  label: string,
): { value: number | null; line: string }
export function locationCardLine(
  kind: LocationKind,
  data: AlprCameraStates | DataCenterSitesResponse | undefined,
  stateCode: string | null,
  city: string | null,
  label: string,
): { value: number | null; line: string } {
  const noun = kind === 'cameras' ? 'cameras' : 'data center sites'
  if (!data) return { value: null, line: 'Not available yet.' }
  let value: number
  let place: string | null = null
  if (kind === 'cameras') {
    const d = data as AlprCameraStates
    if (!d.available) return { value: null, line: 'Not available yet.' }
    if (stateCode) {
      const row = d.states.find((s) => s.state_code === stateCode)
      value = row?.cameras ?? 0
      place = row?.state ?? null
    } else value = d.total
  } else {
    const d = data as DataCenterSitesResponse
    value = activeSiteCount(d)
    place = d.scope?.state ?? null
  }
  if (!stateCode) return { value, line: `Listed ${noun} across the country.` }
  const where = place ?? (label && label !== 'National' ? label.split(' · ')[0] : stateCode)
  if (value === 0) return { value, line: `No listed ${noun} in ${where}.` }
  return { value, line: city ? `Listed ${noun} in ${where}. No count by city yet.` : `Listed ${noun} in ${where}.` }
}
