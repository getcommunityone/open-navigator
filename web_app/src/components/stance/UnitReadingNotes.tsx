import type { DataCenterUnitReadingsResponse } from '../../api/dataCenters'
import { UNIT_READING_COVERAGE_NOTE, UNIT_READING_METHOD_NOTE, unitReadingCountsLine, unitReadingLeftOutLine, unitReadingSummaryLine } from './unitReadingPlaces'

/**
 * #3006: the lines for a data-centers state map drawn from the unit readings. Nothing is shown for a count that is zero.
 *
 * `part="counts"` sits beside the map: meetings and public comments as two separate counts, Open Publica's AI summary on
 * a line of its own, and what the map does not cover. `part="method"` waits under "How to read this map": the meetings
 * that could not be confirmed, and how a comment gets counted.
 */
export default function UnitReadingNotes({ data, part }: { data: DataCenterUnitReadingsResponse | null | undefined; part: 'counts' | 'method' }) {
  if (!data?.available) return null
  if (part === 'method') {
    const leftOut = unitReadingLeftOutLine(data)
    return (
      <div data-testid="unit-reading-method">
        {leftOut && (
          <p className="stance-note" data-testid="unit-reading-left-out">
            {leftOut}
          </p>
        )}
        <p className="stance-note">{UNIT_READING_METHOD_NOTE}</p>
      </div>
    )
  }
  const counts = unitReadingCountsLine(data.totals)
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
