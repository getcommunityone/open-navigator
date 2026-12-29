import { describe, expect, it } from 'vitest'
import { buildResultTabs, formatTabCount, hasUncountedType, openView, resultListState, sortOptionsForTab, totalLabel, defaultTab, tabNoun, unservedTabMessage } from './searchTabState'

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

  it('reports an unserved type instead of empty or timed_out (#4330)', () => {
    expect(resultListState({ total_results: 0, unserved_types: ['organizations'] }, 'organizations')).toBe('unserved')
    expect(resultListState({ total_results: 0, unserved_types: ['organizations'], timed_out_types: ['organizations'] }, 'organizations')).toBe('unserved')
    expect(resultListState({ total_results: 0, unserved_types: ['grants'] }, 'organizations')).toBe('empty')
    expect(unservedTabMessage('organizations')).toContain("Organizations aren't available on this site yet")
    expect(unservedTabMessage('grants')).toContain("Grants aren't available on this site yet")
    expect(unservedTabMessage('persons')).toContain("People aren't available on this site yet")
    expect(unservedTabMessage('other')).toContain("isn't available on this site yet")
  })
})

describe('totalLabel', () => {
  const passages = ['transcript passage', 'transcript passages'] as const
  it('never calls an unfinished count 0 results', () => {
    expect([totalLabel(0, true), totalLabel(1200, true), totalLabel(1200, false), totalLabel(1, false)]).toEqual([
      'Results',
      'At least 1,200 results',
      '1,200 results',
      '1 result',
    ])
  })

  it('names the active tab, never a total across types (#4567)', () => {
    expect([
      totalLabel(1, false, passages),
      totalLabel(1200, false, passages),
      totalLabel(1200, true, passages),
      totalLabel(0, true, passages),
    ]).toEqual(['1 transcript passage', '1,200 transcript passages', 'At least 1,200 transcript passages', 'Results'])
    expect(tabNoun('decisions')).toEqual(['decision', 'decisions'])
    expect(tabNoun('documents')).toEqual(['transcript passage', 'transcript passages'])
    expect(tabNoun('something_new')).toEqual(['result', 'results'])
  })
})

describe('defaultTab (#4567)', () => {
  const keys = ['decisions', 'organizations', 'meetings', 'documents']
  it('opens on the first tab in display order with results, not the largest', () => {
    expect(defaultTab(keys, { decisions: 43, documents: 124105, meetings: 122026 })).toBe('decisions')
  })

  it('skips a tab with no results or no count', () => {
    expect(defaultTab(keys, { decisions: 0, organizations: null, meetings: 5, documents: 9 })).toBe('meetings')
  })

  it('falls back to the first tab when nothing is counted', () => {
    expect(defaultTab(keys, {})).toBe('decisions')
    expect(defaultTab([], {})).toBe('')
  })
})

describe('sortOptionsForTab (#4900)', () => {
  it('offers relevance, date, theme, and outcome for decisions', () => {
    expect(sortOptionsForTab('decisions').map((o) => o.value)).toEqual([
      'relevance',
      'date_desc',
      'date_asc',
      'theme',
      'outcome',
    ])
  })

  it('offers relevance, name, revenue, and assets for organizations', () => {
    expect(sortOptionsForTab('organizations').map((o) => o.value)).toEqual([
      'relevance',
      'name-asc',
      'name-desc',
      'revenue-desc',
      'revenue-asc',
      'assets-desc',
      'assets-asc',
    ])
  })

  it('offers relevance and date sorts for dated tabs', () => {
    for (const tab of ['meetings', 'documents', 'meeting_documents', 'bills', 'news', 'newsletters']) {
      expect(sortOptionsForTab(tab).map((o) => o.value)).toEqual([
        'relevance',
        'date_desc',
        'date_asc',
      ])
    }
  })

  it('offers only relevance for undated non-organization tabs', () => {
    expect(sortOptionsForTab('leaders').map((o) => o.value)).toEqual(['relevance'])
    expect(sortOptionsForTab('topics').map((o) => o.value)).toEqual(['relevance'])
  })
})

describe('openView (#5568)', () => {
  const kinds = ['decisions', 'meetings', 'jurisdictions']
  const counted = { selectedTypes: kinds, shownKeys: ['decisions', 'meetings'], counts: { decisions: 3, meetings: 40 }, countsCurrent: true }
  const waiting = { selectedTypes: kinds, shownKeys: [], counts: {}, countsCurrent: false }

  it('opens every kind together unless one was picked', () => {
    expect(openView({ ...counted, requested: '' })).toMatchObject({ all: true })
    expect(openView({ ...counted, requested: 'meetings' })).toEqual({ tab: 'meetings', all: false, early: false })
  })
  it('opens a picked kind before the others are counted', () => {
    expect(openView({ ...waiting, requested: 'jurisdictions' })).toEqual({ tab: 'jurisdictions', all: false, early: true })
    // The last search's counts had no towns; that says nothing about these words.
    expect(openView({ ...counted, countsCurrent: false, requested: 'jurisdictions' })).toEqual({ tab: 'jurisdictions', all: false, early: true })
  })
  it('shows what did match once the counts say the picked kind has nothing', () => {
    expect(openView({ ...counted, requested: 'jurisdictions' })).toMatchObject({ all: true, early: false })
  })
  it('waits for the counts when no kind was picked, and never opens a kind that isn’t searched', () => {
    expect(openView({ ...waiting, requested: '' })).toEqual({ tab: '', all: false, early: false })
    expect(openView({ ...waiting, requested: 'bills' })).toMatchObject({ early: false })
    expect(openView({ ...waiting, selectedTypes: [...kinds, 'legislation'], requested: 'legislation' })).toMatchObject({ early: false })
  })
})
