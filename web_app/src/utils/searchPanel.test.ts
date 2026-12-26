import { describe, expect, it } from 'vitest'
import { searchPanel } from './searchPanel'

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
})
