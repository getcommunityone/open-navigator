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
