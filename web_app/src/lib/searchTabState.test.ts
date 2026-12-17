import { describe, expect, it } from 'vitest'
import { buildResultTabs, formatTabCount, hasUncountedType, resultListState, totalLabel } from './searchTabState'

const TABS = [
  { key: 'decisions', label: 'Decisions' },
  { key: 'meetings', label: 'Meetings' },
  { key: 'legislation', label: 'Legislation' },
  { key: 'bills', label: 'Bills' },
  { key: 'news', label: 'News' },
] as const

describe('buildResultTabs (#4162)', () => {
  it('keeps the tab of a type asked for whose count is missing, with no number', () => {
    const { tabs, counts } = buildResultTabs(TABS, ['decisions', 'meetings', 'bills'], { decisions: 4, bills: 2 })
    expect(tabs.map((t) => t.key)).toEqual(['decisions', 'meetings', 'legislation', 'bills'])
    expect(counts.meetings).toBeNull()
    expect(formatTabCount(counts.meetings)).toBe('—')
    expect(formatTabCount(counts.decisions)).toBe('4')
  })

  it('still hides a type whose count is 0', () => {
    const { tabs, counts } = buildResultTabs(TABS, ['decisions', 'bills'], { decisions: 4, bills: 0 })
    expect(tabs.map((t) => t.key)).toEqual(['decisions', 'legislation'])
    expect(counts.bills).toBeUndefined()
  })

  it('never shows a tab for a type that was not asked for', () => {
    const { tabs } = buildResultTabs(TABS, ['decisions'], { decisions: 1 })
    expect(tabs.map((t) => t.key)).toEqual(['decisions', 'legislation'])
  })

  it('shows only Legislation before the counts arrive', () => {
    const { tabs } = buildResultTabs(TABS, ['decisions'], undefined, false)
    expect(tabs.map((t) => t.key)).toEqual(['legislation'])
  })
})

describe('hasUncountedType (#4162)', () => {
  it('is true when a type asked for has no count, so a zero total is not "no results"', () => {
    expect(hasUncountedType(['meetings', 'bills'], { bills: 0 })).toBe(true)
    expect(hasUncountedType(['meetings', 'bills'], { meetings: 0, bills: 0 })).toBe(false)
    expect(hasUncountedType(['legislation'], {})).toBe(false)
  })
})

describe('resultListState (#4162)', () => {
  it('says a timed-out list took too long, never "no results"', () => {
    expect(resultListState({ total_results: 0, timed_out_types: ['meetings'] }, 'meetings')).toBe('timed_out')
    // Even when the count came back, a list that timed out has no rows to show.
    expect(resultListState({ total_results: 119197, timed_out_types: ['meetings'] }, 'meetings')).toBe('timed_out')
  })

  it('says no results only when the list finished with none', () => {
    expect(resultListState({ total_results: 0, timed_out_types: [] }, 'meetings')).toBe('empty')
    expect(resultListState({ total_results: 0 }, 'meetings')).toBe('empty')
    expect(resultListState({ total_results: 0, timed_out_types: ['bills'] }, 'meetings')).toBe('empty')
    expect(resultListState({ total_results: 5, timed_out_types: [] }, 'meetings')).toBe('results')
  })
})

describe('totalLabel', () => {
  it('never calls an unfinished count 0 results', () => {
    expect([totalLabel(0, true), totalLabel(1200, true), totalLabel(1200, false), totalLabel(1, false)]).toEqual([
      'Results',
      'At least 1,200 results',
      '1,200 results',
      '1 result',
    ])
  })
})
