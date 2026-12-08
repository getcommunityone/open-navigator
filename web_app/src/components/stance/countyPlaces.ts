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

/** The county's reading by side, from the map's own counts (never fetched or computed here). */
export interface CountySides {
  against: number
  for: number
}

const fmt = (n: number) => n.toLocaleString('en-US')
const meetingsWord = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`

/**
 * The one-line summary above the card (#2450): "Etowah County: 14 meetings on community health", then ", 3 against · 1 for"
 * only when the county's reading has sides, and "(showing the newest 20)" when the list is cut. Real counts only.
 */
export function countyMeetingsSummary(countyName: string, total: number, shown: number, subject: string, sides?: CountySides | null): string {
  const side = sides
    ? [sides.against > 0 ? `${fmt(sides.against)} against` : '', sides.for > 0 ? `${fmt(sides.for)} for` : ''].filter(Boolean).join(' · ')
    : ''
  const cut = total > shown ? ` (showing the newest ${fmt(shown)})` : ''
  return `${countyName}: ${meetingsWord(total)} on ${subject}${side ? `, ${side}` : ''}${cut}`
}

/** The page a step lands on: clamped to the list, never wrapping round. */
export const stepPage = (page: number, count: number, step: -1 | 1): number => Math.max(0, Math.min(count - 1, page + step))

/** Which way an arrow key pages (Left = previous, Right = next); null for any other key. */
export const pagerKeyStep = (key: string): -1 | 1 | null => (key === 'ArrowLeft' ? -1 : key === 'ArrowRight' ? 1 : null)

/** The next page for a click again on the picked place (#2450): one on, the first again after the last. */
export const wrapNext = (page: number, count: number): number => (count > 0 ? (page + 1) % count : 0)
