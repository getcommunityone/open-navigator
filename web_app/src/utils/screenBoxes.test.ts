import { describe, expect, it } from 'vitest'
import type { TopicSaidCounts } from '../api/topics'
import { saidBoxes } from './screenBoxes'

// Test values only: none of this is served.
const counts = (over: Partial<TopicSaidCounts> = {}): TopicSaidCounts => ({
  against: 4, for: 9, split: 2, silent: 30, unread: 1200, vote_advanced: 5, vote_blocked: 1, vote_tabled: 0,
  with_person: 6, public_position_meetings: 15, in_passing: 25, ...over,
})

describe('saidBoxes: every meeting once (#5615)', () => {
  it('adds up to the topic’s meetings, with the ones in passing inside the read ones', () => {
    const spec = saidBoxes(counts(), 'Alabama')!
    expect(spec.groups.reduce((n, g) => n + g.count, 0)).toBe(4 + 9 + 2 + 30 + 1200)
    expect(spec.groups.map((g) => [g.label, g.count])).toEqual([
      ['Public against', 4],
      ['Public for', 9],
      ['Public split', 2],
      ['Read, no side taken', 30],
      ['Not read yet', 1200],
    ])
  })

  it('says how many were read, never that all of them were', () => {
    expect(saidBoxes(counts(), 'Alabama')!.title).toBe('Alabama: 45 of 1,245 meetings read; the public took a side in 15')
  })

  it('says so when none is read, however many mention the topic', () => {
    const none = counts({ against: 0, for: 0, split: 0, silent: 0, unread: 800, in_passing: 0, public_position_meetings: 0 })
    expect(saidBoxes(none, 'Alabama')!.title).toBe("No meeting in Alabama is read for the public's position yet")
    expect(saidBoxes(none, 'National')!.title).toBe("No meeting nationwide is read for the public's position yet")
  })

  it('draws nothing without counts', () => {
    expect(saidBoxes(null, 'Alabama')).toBeNull()
  })
})
