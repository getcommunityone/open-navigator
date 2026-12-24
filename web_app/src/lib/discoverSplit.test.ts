import { describe, expect, it } from 'vitest'
import { discoverAllSearched, discoverSearched, discoverSplit } from './discoverSplit'

describe('discoverSplit (#4228)', () => {
  it('names the three counts', () => {
    expect(discoverSplit({ done: 1200, failed: 3005, searched_none: 5, not_searched: 3000 })).toBe(
      '1,200 with a video or channel · 5 searched, nothing found · 3,000 not searched yet',
    )
  })
  it('names places with a channel but no recent meetings (#5149)', () => {
    expect(discoverSplit({ done: 282, failed: 36, searched_none: 27, not_searched: 3, needs_channel: 6 })).toBe(
      '282 with a video or channel · 27 searched, nothing found · 3 not searched yet · 6 with a channel but no recent meetings',
    )
  })
  it('shows only the found count for a report saved before the split', () => {
    expect(discoverSplit({ done: 1200, failed: 3005 })).toBe('1,200 with a video or channel')
    expect(discoverSplit({ done: 1200, failed: 3005, searched_none: 0, not_searched: 0 })).toBe(
      '1,200 with a video or channel',
    )
  })
})

describe('discoverSearched and discoverAllSearched (#5216)', () => {
  it('counts every place searched, found or not, so a finished Filter reads 318 of 318', () => {
    const row = { done: 290, failed: 28, total: 318, searched_none: 25, not_searched: 0, needs_channel: 3 }
    expect(discoverSearched(row)).toBe(318)
    expect(discoverAllSearched(row)).toBe(true)
  })
  it('leaves out places not searched yet', () => {
    const row = { done: 1200, failed: 3005, total: 4205, searched_none: 5, not_searched: 3000 }
    expect(discoverSearched(row)).toBe(1205)
    expect(discoverAllSearched(row)).toBe(false)
  })
  it('counts only the found places for a report saved before the split', () => {
    const row = { done: 1200, failed: 3005, total: 4205 }
    expect(discoverSearched(row)).toBe(1200)
    expect(discoverAllSearched(row)).toBe(false)
  })
  it('never calls an empty row finished', () => {
    expect(discoverAllSearched({ done: 0, failed: 0, total: 0, searched_none: 0, not_searched: 0 })).toBe(false)
  })
})
