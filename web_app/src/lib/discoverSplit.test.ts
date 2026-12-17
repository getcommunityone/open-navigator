import { describe, expect, it } from 'vitest'
import { discoverSplit } from './discoverSplit'

describe('discoverSplit (#4228)', () => {
  it('names the three counts', () => {
    expect(discoverSplit({ done: 1200, failed: 3005, searched_none: 5, not_searched: 3000 })).toBe(
      '1,200 with a video or channel · 5 searched, nothing found · 3,000 not searched yet',
    )
  })
  it('shows only the found count for a report saved before the split', () => {
    expect(discoverSplit({ done: 1200, failed: 3005 })).toBe('1,200 with a video or channel')
    expect(discoverSplit({ done: 1200, failed: 3005, searched_none: 0, not_searched: 0 })).toBe(
      '1,200 with a video or channel',
    )
  })
})
