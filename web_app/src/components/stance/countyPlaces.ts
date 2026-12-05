/** The pieces of a by-place row these helpers read (the map's PlaceCount has more). */
export interface PlaceLike {
  jurisdiction_id: string
  jurisdiction_name?: string | null
  jurisdiction_type?: string | null
  meetings: number
}

/** A town as people say it ("Casa Grande", not "Casa Grande city"): only the Census's lowercase suffix is dropped. */
export const townName = (p: PlaceLike): string =>
  (p.jurisdiction_name ?? '').trim().replace(/\s+(city|town|village|borough|CDP)$/, '')

export const isSchoolDistrict = (p: PlaceLike): boolean => p.jurisdiction_type === 'school_district'

/** What the place is, in words, for a hover, an aria-label and the key. */
export function placeKind(p: PlaceLike): 'school district' | 'county government' | 'city or town' {
  if (isSchoolDistrict(p)) return 'school district'
  if (p.jurisdiction_type === 'county') return 'county government'
  return 'city or town'
}

const plural = (n: number) => `${n.toLocaleString('en-US')} ${n === 1 ? 'meeting' : 'meetings'}`

/** A ring's accessible name: the place, what it is, and its real count. */
export const ringLabel = (p: PlaceLike): string =>
  `${(p.jurisdiction_name ?? p.jurisdiction_id).trim()}, ${placeKind(p)}: ${plural(p.meetings)}`

/**
 * The governments in one county that have meetings on record (#1707): towns and school districts, each a place the story can
 * narrow to, most meetings first; and the county's own government, which names no town and so can't. Places with no meetings
 * are left out, so a county with none is an empty list, never an invented one.
 */
export function placesInCounty<P extends PlaceLike>(places: readonly P[] | undefined): { towns: P[]; governments: P[] } {
  const withMeetings = (places ?? []).filter((p) => p.meetings > 0)
  const byCount = (a: P, b: P) => b.meetings - a.meetings || townName(a).localeCompare(townName(b))
  return {
    towns: withMeetings.filter((p) => p.jurisdiction_type !== 'county' && townName(p)).sort(byCount),
    governments: withMeetings.filter((p) => p.jurisdiction_type === 'county').sort(byCount),
  }
}

/** The most governments the meetings endpoint reads at once (#1894); a county has far fewer. */
export const MAX_COUNTY_PLACE_IDS = 50

/** The jurisdiction_ids of every government in the county that has meetings on record: its towns, school districts and the county's own. */
export function countyPlaceIds<P extends PlaceLike>(places: readonly P[] | undefined): string[] {
  const { towns, governments } = placesInCounty(places)
  return [...towns, ...governments].map((p) => p.jurisdiction_id).slice(0, MAX_COUNTY_PLACE_IDS)
}

/** The meetings shown before "More": three, so a phone's list stays short (#1894). */
export const COUNTY_MEETINGS_SHOWN = 3

/** The first few meetings, or all of them once the reader asks; the rest is how many are waiting behind "More". */
export function visibleMeetings<T>(items: readonly T[], showAll: boolean, shown = COUNTY_MEETINGS_SHOWN): { shown: T[]; hidden: number } {
  const n = showAll ? items.length : Math.min(shown, items.length)
  return { shown: items.slice(0, n), hidden: items.length - n }
}

/** A meeting's date as people read it ("May 7, 2026"), from the ISO date as given: no timezone shift; '' when there is none. */
export function meetingDateLabel(iso?: string | null): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? '')
  if (!m) return ''
  const names = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
  const month = names[Number(m[2]) - 1]
  return month ? `${month} ${Number(m[3])}, ${m[1]}` : ''
}
