import type { DataCenterUnitReadingsResponse } from '../../api/dataCenters'
import { unitReadingWords } from './unitReadingTopics'
import { UNIT_READING_COVERAGE_NOTE, UNIT_READING_METHOD_NOTE, unitReadingCountsLine, unitReadingLeftOutLine, unitReadingSummaryLine } from './unitReadingPlaces'

/**
 * #3006, #3025: the lines for a topic's state map drawn from the unit readings (data centers when no topic is given).
 * Nothing is shown for a count that is zero.
 *
 * `part="counts"` sits beside the map: meetings and public comments as two separate counts, Open Publica's AI summary on
 * a line of its own, and what the map does not cover. `part="method"` waits under "How to read this map": the meetings
 * that could not be confirmed, what "for" and "against" mean on the topic, and how a comment gets counted.
 */
export default function UnitReadingNotes({ data, part, topicSlug }: { data: DataCenterUnitReadingsResponse | null | undefined; part: 'counts' | 'method'; topicSlug?: string }) {
  if (!data?.available) return null
  const words = unitReadingWords(topicSlug) ?? undefined
  if (part === 'method') {
    const leftOut = unitReadingLeftOutLine(data, words)
    return (
      <div data-testid="unit-reading-method">
        {leftOut && (
          <p className="stance-note" data-testid="unit-reading-left-out">
            {leftOut}
          </p>
        )}
        {words?.sidesMean && (
          <p className="stance-note" data-testid="unit-reading-sides">
            {words.sidesMean}
          </p>
        )}
        <p className="stance-note">{UNIT_READING_METHOD_NOTE}</p>
      </div>
    )
  }
  const counts = unitReadingCountsLine(data.totals, words)
  const summary = unitReadingSummaryLine(data.totals)
  return (
    <div data-testid="unit-reading-notes">
      {counts && (
        <p className="stance-note" data-testid="unit-reading-counts">
          {counts}
        </p>
      )}
      {summary && (
        <p className="stance-note" data-testid="unit-reading-summary">
          {summary}
        </p>
      )}
      <p className="stance-note" data-testid="unit-reading-coverage">
        {UNIT_READING_COVERAGE_NOTE}
      </p>
    </div>
  )
}
