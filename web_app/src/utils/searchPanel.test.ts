import { describe, expect, it } from 'vitest'
import { optionKey, searchPanel, stepOption, type PanelOption } from './searchPanel'

const questions = [
  { question_id: 'a', canonical_text: 'Should we allow short-term rentals?', discussion_meeting_count: 5 },
  { question_id: 'b', canonical_text: 'Should we build bike lanes and paths?', discussion_meeting_count: 9 },
]
const recent = [{ label: 'zoning' }, { label: 'City Council', url: '/meetings/1', kind: 'Meeting' }]
const labels = (groups: ReturnType<typeof searchPanel>) => groups.map((g) => [g.title, g.options.map((o) => o.label)])

describe('searchPanel', () => {
  it('offers what was opened and searched, then the most discussed questions, on an empty box', () => {
    expect(labels(searchPanel({ query: '', recent, questions }))).toEqual([
      ['Recent', ['City Council']],
      [undefined, ['zoning']],
      ['Try searching for', ['Should we build bike lanes and paths?', 'Should we allow short-term rentals?']],
    ])
  })

  it('recommends matching questions and records while typing', () => {
    const groups = searchPanel({
      query: 'bike',
      recent,
      questions,
      results: { meetings: [{ title: 'Bike board', url: '/meetings/2' }, { title: 'No page', url: null }] },
    })
    expect(labels(groups)).toEqual([
      [undefined, ['Search all results for “bike”']],
      ['Recommended questions', ['Should we build bike lanes and paths?']],
      ['Matches', ['Bike board']],
    ])
    expect(groups[1].options[0].words).toBe('bike lanes')
  })

  it('puts the matching towns first while typing, and none on an empty box (#5568)', () => {
    const towns: PanelOption[] = [{ label: 'Testville, AL', icon: 'town', url: '/jurisdiction/testville_01' }]
    expect(labels(searchPanel({ query: 'testv', recent, questions, towns }))).toEqual([
      ['Towns', ['Testville, AL']],
      [undefined, ['Search all results for “testv”']],
    ])
    expect(labels(searchPanel({ query: 'testv', recent, questions, towns: [] }))[0][0]).toBeUndefined()
    expect(labels(searchPanel({ query: '', recent, questions, towns })).map(([title]) => title)).not.toContain('Towns')
  })
})

describe('the highlighted suggestion (#5568)', () => {
  const words: PanelOption = { label: 'Search all results for “testv”', icon: 'search', words: 'testv' }
  const town: PanelOption = { label: 'Testville, AL', icon: 'town', url: '/jurisdiction/testville_01' }

  it('goes down and up, round the ends', () => {
    const list = [town, words]
    expect(stepOption(list, null, 1)).toBe(optionKey(town))
    expect(stepOption(list, null, -1)).toBe(optionKey(words))
    expect(stepOption(list, optionKey(town), 1)).toBe(optionKey(words))
    expect(stepOption(list, optionKey(words), 1)).toBe(optionKey(town))
    expect(stepOption([], null, 1)).toBeNull()
  })

  it('stays on what was highlighted when the towns arrive on top', () => {
    const active = stepOption([words], null, 1)
    expect([town, words].findIndex((o) => optionKey(o) === active)).toBe(1)
  })
})
