// #3199: the admin news refresh helpers.
import { describe, expect, it } from 'vitest'
import { defaultSelection, googleNewsUrl, newsQuery, storyDateLabel } from './newsPaste'

describe('newsQuery / googleNewsUrl', () => {
  it('builds the owner’s search from the topic and state names', () => {
    expect(newsQuery('Data centers', 'Alabama')).toBe('data centers alabama')
    expect(googleNewsUrl('data centers alabama')).toBe('https://www.google.com/search?tbm=nws&q=data+centers+alabama')
  })
  it('has no link for an empty search', () => {
    expect(googleNewsUrl('  ')).toBe('')
  })
})

describe('storyDateLabel', () => {
  it('marks a date counted back from a relative age as about', () => {
    expect(storyDateLabel('2026-12-07T18:00:00Z', 'about')).toBe('about Dec 7, 2026')
  })
  it('shows a printed date plainly, and nothing when there is no date', () => {
    expect(storyDateLabel('2025-12-03T00:00:00Z', 'day')).toBe('Dec 3, 2025')
    expect(storyDateLabel(null, null)).toBeNull()
  })
})

describe('defaultSelection', () => {
  it('ticks every story except those already saved', () => {
    expect([...defaultSelection([{ position: 1, duplicate: false }, { position: 2, duplicate: true }])]).toEqual([1])
  })
})
