import { describe, expect, it } from 'vitest'
import { quoteForTile } from './quoteForTile'

describe('quoteForTile (#2610)', () => {
  const qs = ['a', 'b', 'c']

  it('divides a state’s tiles west to east among its quotes, in contiguous runs', () => {
    const picks = Array.from({ length: 9 }, (_, i) => quoteForTile(qs, i, 9))
    expect(picks).toEqual(['a', 'a', 'a', 'b', 'b', 'b', 'c', 'c', 'c'])
  })

  it('is stable: the same tile always shows the same quote', () => {
    expect(quoteForTile(qs, 50, 192)).toBe(quoteForTile(qs, 50, 192))
  })

  it('reaches every quote, whatever the tile count', () => {
    for (const n of [3, 4, 7, 35, 192]) expect(new Set(Array.from({ length: n }, (_, i) => quoteForTile(qs, i, n)))).toEqual(new Set(qs))
  })

  it('a state with one quote keeps it on every tile; none gives undefined', () => {
    expect(Array.from({ length: 5 }, (_, i) => quoteForTile(['only'], i, 5))).toEqual(Array(5).fill('only'))
    expect(quoteForTile([], 0, 5)).toBeUndefined()
  })

  it('clamps a tile index out of range', () => {
    expect(quoteForTile(qs, -3, 9)).toBe('a')
    expect(quoteForTile(qs, 99, 9)).toBe('c')
    expect(quoteForTile(qs, 0, 0)).toBe('a')
  })
})
