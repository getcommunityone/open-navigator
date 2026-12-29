// The three cases a place can be in on a topic map (#1693). A place with no meeting on the topic is one of two things:
// we record its meetings and the topic never came up (quiet), or we have no recordings from it (none). Drawn the same,
// missing coverage reads as calm. The counts come from GET /api/coverage/recorded-meetings (recorded meetings in a
// state); a place whose coverage isn't known yet is `unknown` and is drawn as before, never as `none`.
export type CoverageCase = 'came_up' | 'quiet' | 'none' | 'unknown'

/**
 * @param topicMeetings meetings where the topic came up in the place (0 or missing: none).
 * @param recordedMeetings every meeting we record from the place, from the coverage endpoint; null/undefined when it
 *   isn't served or hasn't loaded.
 */
export function coverageCase(topicMeetings: number | null | undefined, recordedMeetings: number | null | undefined): CoverageCase {
  if ((topicMeetings ?? 0) > 0) return 'came_up'
  if (recordedMeetings == null) return 'unknown'
  return recordedMeetings > 0 ? 'quiet' : 'none'
}

const fmt = (n: number) => n.toLocaleString('en-US')

/** The hover line for a place with no meeting on the topic, or null while its coverage is unknown. `subject` is the topic's words. */
export function coverageCaseLine(name: string, kind: CoverageCase, recordedMeetings: number | null | undefined, subject: string): string | null {
  if (kind === 'quiet' && recordedMeetings != null) {
    return `${name}: we record ${fmt(recordedMeetings)} ${recordedMeetings === 1 ? 'meeting' : 'meetings'} here; none mention ${subject}.`
  }
  if (kind === 'none') return `${name}: no recordings from here yet.`
  return null
}

/**
 * A county's recorded meetings on the county map (#1918), from the per-county shares the map already builds from the places
 * API's `recorded_places` (#3202): every government with recorded meetings, placed on counties the same way as the topic's
 * meetings. Undefined while that list isn't served (coverage unknown, never "none"); 0 for a county none of them falls in.
 */
export function countyRecorded(shares: ReadonlyMap<string, { recorded: number | null }> | null | undefined, countyId: string): number | undefined {
  if (shares == null) return undefined
  const s = shares.get(countyId)
  if (!s) return 0
  // A county whose governments carry no recorded count is unknown, never "none".
  return s.recorded ?? undefined
}

/**
 * Whether every recorded government can be placed on a county (#1918): it has a county geoid, is a county with its own geoid,
 * or has coordinates. While one can't be, any county might be its home, so the map draws no county as "no recordings".
 */
export function recordedAllPlaceable(
  rec: readonly { jurisdiction_type: string | null; geoid: string | null; county_geoid?: string | null; latitude: number | null; longitude: number | null }[] | null | undefined,
): boolean {
  if (rec == null) return false
  return rec.every((r) => Boolean(r.county_geoid) || (r.jurisdiction_type === 'county' && Boolean(r.geoid)) || (r.latitude != null && r.longitude != null))
}

/** The county map's fill for a county we have no recordings from (#1918): near-white, drawn with a grey outline. */
export const COUNTY_NO_RECORDINGS_FILL = '#fafaf9'
/** Its outline: a mid grey, so a run of such counties doesn't outweigh the shaded ones (#5408). */
export const COUNTY_NO_RECORDINGS_STROKE = '#a8a29e'
/** Its key row's words. */
export const COUNTY_NO_RECORDINGS_LABEL = 'No recordings from here yet (outlined)'
