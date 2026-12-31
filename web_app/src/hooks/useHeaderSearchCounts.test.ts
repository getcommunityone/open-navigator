// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { formatKindCount, kindCountsFromResponses } from './useHeaderSearchCounts'

describe('kindCountsFromResponses (#5884)', () => {
  it('maps all 7 chip categories from counts_only responses', () => {
    expect(
      kindCountsFromResponses(
        { leaders: 8, meetings: 934, events: 11, decisions: 678, jurisdictions: 5, topics: 574 },
        { nonprofit: 1407, church: 86 },
      ),
    ).toEqual({
      officials: 8,
      meetings: 934,
      events: 11,
      decisions: 678,
      towns: 5,
      topics: 574,
      nonprofits: 1407,
    })
  })

  it('prefers the unscoped nationwide townsTotal over place-scoped jurisdictions', () => {
    expect(kindCountsFromResponses({ jurisdictions: 5, meetings: 934 }, null, 85656)).toEqual({
      meetings: 934,
      towns: 85656,
    })
  })

  it('omits missing, undefined, null, or non-finite counts instead of inventing zero', () => {
    expect(
      kindCountsFromResponses(
        { leaders: undefined, meetings: Number.NaN, events: Number.POSITIVE_INFINITY },
        null,
      ),
    ).toEqual({})
  })

  it('keeps genuine zero counts', () => {
    expect(kindCountsFromResponses({ events: 0 }, { nonprofit: 0 })).toEqual({
      events: 0,
      nonprofits: 0,
    })
  })
})

describe('formatKindCount (#5884)', () => {
  it('formats numbers with separators, preserves 0, and returns null when missing', () => {
    expect(formatKindCount(92058)).toBe('92,058')
    expect(formatKindCount(0)).toBe('0')
    expect(formatKindCount(undefined)).toBeNull()
    expect(formatKindCount(Number.NaN)).toBeNull()
  })
})
