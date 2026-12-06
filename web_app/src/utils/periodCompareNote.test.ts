import { describe, expect, it } from 'vitest'
import type { PeriodCompareResponse } from '../api/topicTimeline'
import { noComparisonNote } from './periodCompareNote'

// #1202: the period dumbbell says which reason applies when it has nothing to draw. Stand-in responses, not data.
const base: PeriodCompareResponse = {
  topic: 'data-centers',
  scope: { level: 'national', state_code: null, state: null, city: null },
  from_year: '2025',
  to_year: '2026',
  grain: 'state',
  min_recorded_meetings: 20,
  min_topic_meetings: 3,
  hidden_rows: 0,
  coverage_available: true,
  rows: [],
}

describe('noComparisonNote', () => {
  it('says the yearly counts are not loaded when coverage is unavailable', () => {
    const note = noComparisonNote({ ...base, coverage_available: false }, 'National')
    expect(note).toBe('No comparison to draw for National yet: the yearly counts of recorded meetings per state have not been loaded.')
  })

  it('says no meetings on the topic when the counts are there', () => {
    const note = noComparisonNote(base, 'Alabama')
    expect(note).toBe('No comparison to draw for Alabama: no meetings on the topic are on record for 2025 or 2026.')
  })

  it('names towns at state scope', () => {
    expect(noComparisonNote({ ...base, grain: 'place', coverage_available: false }, 'Alabama')).toContain('per town')
  })
})
