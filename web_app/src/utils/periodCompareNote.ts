import type { PeriodCompareResponse } from '../api/topicTimeline'

/**
 * What the period dumbbell says when it has no rows and none were hidden (#1202): the yearly counts of recorded
 * meetings aren't loaded (`coverage_available` false), or they are and the topic has no meetings in either year.
 * Before #1202 the chart could not tell the two apart and named both.
 */
export function noComparisonNote(d: Pick<PeriodCompareResponse, 'coverage_available' | 'from_year' | 'to_year' | 'grain'>, scopeLabel: string): string {
  if (!d.coverage_available) {
    return `No comparison to draw for ${scopeLabel} yet: the yearly counts of recorded meetings per ${d.grain === 'state' ? 'state' : 'town'} have not been loaded.`
  }
  return `No comparison to draw for ${scopeLabel}: no meetings on the topic are on record for ${d.from_year} or ${d.to_year}.`
}
