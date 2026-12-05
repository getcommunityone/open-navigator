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
