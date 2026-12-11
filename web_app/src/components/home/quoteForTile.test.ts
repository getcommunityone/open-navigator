import { describe, expect, it } from 'vitest'
import { preferSpoken, quoteForTile, sameQuoteRun, speakerRank } from './quoteForTile'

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

describe('preferSpoken (#3057)', () => {
  const named = { id: 'named', speakerName: 'Rob D.', role: null }
  const roleOnly = { id: 'role', speakerName: null, role: 'Resident' }
  const none1 = { id: 'none1', speakerName: null, role: null }
  const none2 = { id: 'none2', speakerName: null, role: null }

  it('puts a named quote first, then a role-only one, keeping the served order inside each group', () => {
    expect(preferSpoken([none1, roleOnly, none2, named]).map((q) => q.id)).toEqual(['named', 'role', 'none1', 'none2'])
  })

  it('leaves quotes with no speaker information in their order', () => {
    const list = [none1, none2]
    expect(preferSpoken(list)).toBe(list)
  })

  it('treats a blank name as no name', () => {
    expect(speakerRank({ speakerName: '  ', role: 'Council member' })).toBe(1)
    expect(speakerRank({ speakerName: '  ', role: ' ' })).toBe(2)
  })

  it('a state with a named quote shows it on every tile of a one-run state', () => {
    const list = preferSpoken([none1, named])
    expect(quoteForTile(list, 0, 1)?.id).toBe('named')
  })
})

describe('sameQuoteRun (#3057)', () => {
  const tile = (rank: number) => ({ code: 'AL', rank, stateCount: 9 })

  it('is true for two tiles of one state in one quote run, so the hover need not re-render the map', () => {
    expect(sameQuoteRun(3, tile(0), tile(2))).toBe(true)
    expect(sameQuoteRun(3, tile(3), tile(5))).toBe(true)
  })

  it('is false when the move crosses into the next quote run or another state', () => {
    expect(sameQuoteRun(3, tile(2), tile(3))).toBe(false)
    expect(sameQuoteRun(3, tile(0), { code: 'GA', rank: 0, stateCount: 9 })).toBe(false)
  })

  it('a state with one quote or none stays on one card across all its tiles', () => {
    expect(sameQuoteRun(1, tile(0), tile(8))).toBe(true)
    expect(sameQuoteRun(0, tile(0), tile(8))).toBe(true)
  })
})
