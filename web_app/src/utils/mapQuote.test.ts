import { describe, expect, it } from 'vitest'
import { pickZoneIndex, stanceFromPublicLean } from './mapQuote'

describe('pickZoneIndex (#1357)', () => {
  it('returns 0 when there is only one quote, one box, or rank 0', () => {
    expect(pickZoneIndex(0, 10, 3)).toBe(0)
    expect(pickZoneIndex(5, 10, 1)).toBe(0)
    expect(pickZoneIndex(0, 1, 3)).toBe(0)
    expect(pickZoneIndex(-2, 10, 3)).toBe(0)
  })

  it('partitions a state or band into contiguous zones across all quotes', () => {
    // 60 boxes across 2 quotes: 0..29 -> 0, 30..59 -> 1
    expect(pickZoneIndex(0, 60, 2)).toBe(0)
    expect(pickZoneIndex(29, 60, 2)).toBe(0)
    expect(pickZoneIndex(30, 60, 2)).toBe(1)
    expect(pickZoneIndex(59, 60, 2)).toBe(1)

    // 90 boxes across 3 quotes: thirds
    expect(pickZoneIndex(0, 90, 3)).toBe(0)
    expect(pickZoneIndex(29, 90, 3)).toBe(0)
    expect(pickZoneIndex(30, 90, 3)).toBe(1)
    expect(pickZoneIndex(59, 90, 3)).toBe(1)
    expect(pickZoneIndex(60, 90, 3)).toBe(2)
    expect(pickZoneIndex(89, 90, 3)).toBe(2)
  })

  it('gives distinct quotes to adjacent boxes in tiny states with fewer boxes than quotes', () => {
    expect(pickZoneIndex(0, 2, 3)).toBe(0)
    expect(pickZoneIndex(1, 2, 3)).toBe(1)
  })
})

describe('stanceFromPublicLean', () => {
  it('maps topic public_stance strings to map band sides', () => {
    expect(stanceFromPublicLean('against')).toBe('against')
    expect(stanceFromPublicLean('for')).toBe('for')
    expect(stanceFromPublicLean('split')).toBe('neutral')
    expect(stanceFromPublicLean('silent')).toBeNull()
    expect(stanceFromPublicLean(null)).toBeNull()
  })
})
