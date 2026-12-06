import { describe, expect, it } from 'vitest'
import { STORIES } from './dataStory'
import { topicStateQuotes } from './topicStateQuotes'

// #2042: the Data Center Story's maps read the v4 readings of the data-centers topic through the same routes as TopicStory.
describe('Data Center Story wiring', () => {
  it('names the curated topic its maps read', () => {
    expect(STORIES['data-centers']!.topicId).toBe(100001)
  })
  it('quotes only real excerpts, by state, in the topic story shape', () => {
    const q = topicStateQuotes(
      [
        { state_code: 'VA', jurisdiction_name: 'Loudoun County', excerpt: 'a <mark>data center</mark> here', date: '2026-01-02', title: 'Board', public_stance: 'against' },
        { state_code: 'VA', excerpt: null },
        { state_code: null, excerpt: 'x' },
      ] as never,
      'data-centers',
      'data centers',
    )
    expect([...q.keys()]).toEqual(['VA'])
    expect(q.get('VA')).toHaveLength(1)
    expect(q.get('VA')![0]).toMatchObject({ place: 'Loudoun County, VA', text: 'a <mark>data center</mark> here' })
    expect(topicStateQuotes(undefined, 'data-centers', 'data centers').size).toBe(0)
  })
})
