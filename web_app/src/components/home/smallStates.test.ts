import { describe, expect, it } from 'vitest'
import { PHONE_MAP_PX, TAP_MIN_PX, openStateLabel, smallStateCodes, stateBoxesFromSquares, type StateBox } from './smallStates'

// Test-only geometry: nothing here is served by the app. The map's view box is 983 wide.
const VB = 983
const box = (code: string, w: number, h: number): StateBox => ({ code, bbox: [10, 10, 10 + w, 10 + h] })

describe('smallStateCodes (#1690): the states too small to tap at the phone width', () => {
  it('uses a 24px target and the width measured at 390px', () => {
    expect(TAP_MIN_PX).toBe(24)
    expect(PHONE_MAP_PX).toBe(327)
  })
  it('lists a state whose drawn box is under 24px in either direction', () => {
    // 327 / 983 is about 0.333 px per unit: 60 units is 20px, 80 units is 26.6px.
    const out = smallStateCodes([box('AA', 60, 200), box('BB', 200, 60), box('CC', 80, 80)], VB, PHONE_MAP_PX)
    expect(out).toEqual(['AA', 'BB'])
  })
  it('lists nothing when every state is big enough, and scales with the drawn width', () => {
    expect(smallStateCodes([box('AA', 60, 60)], VB, 983)).toEqual([])
    expect(smallStateCodes([box('AA', 60, 60)], VB, 327)).toEqual(['AA'])
  })
  it('treats exactly 24px as big enough', () => {
    expect(smallStateCodes([box('AA', 72, 72)], 983, 983 / 3)).toEqual([])
  })
  it('keeps the order it was given and skips boxes with no code or no size', () => {
    const out = smallStateCodes([box('ZZ', 10, 10), { code: null, bbox: [0, 0, 1, 1] }, box('AA', 10, 10)], VB, PHONE_MAP_PX)
    expect(out).toEqual(['ZZ', 'AA'])
  })
  it('returns nothing for a bad width', () => {
    expect(smallStateCodes([box('AA', 1, 1)], 0, PHONE_MAP_PX)).toEqual([])
    expect(smallStateCodes([box('AA', 1, 1)], VB, 0)).toEqual([])
  })
})

describe('openStateLabel (#1690)', () => {
  it('is the keyboard hint\'s wording as a name', () => {
    expect(openStateLabel('Rhode Island')).toBe('Open the Rhode Island story')
  })
})

describe('stateBoxesFromSquares (#1690): a state\'s box is the union of the squares drawn for it', () => {
  // Test-only grid: nothing here is served by the app. Squares are centred on x, y, `size` units on a side.
  const sq = (code: string | null, x: number, y: number, size = 10) => ({ code, x, y, size })
  const grid = [
    // QQ: two squares side by side, 20 x 10 units.
    sq('QQ', 15, 15), sq('QQ', 25, 15),
    // MM: a 4 x 4 block of squares, 40 x 40 units.
    ...[0, 1, 2, 3].flatMap((i) => [0, 1, 2, 3].map((j) => sq('MM', 105 + i * 10, 105 + j * 10))),
    // II: two islands far apart, one square each: the union spans both.
    sq('II', 205, 205), sq('II', 305, 255),
    // A square with no code is not a state.
    sq(null, 500, 500),
  ]
  it('returns one box per state, in the order the states first appear', () => {
    expect(stateBoxesFromSquares(grid).map((b) => b.code)).toEqual(['QQ', 'MM', 'II'])
  })
  it('is the union of the squares (their edges, not their centres)', () => {
    const by = Object.fromEntries(stateBoxesFromSquares(grid).map((b) => [b.code, b.bbox]))
    expect(by.QQ).toEqual([10, 10, 30, 20])
    expect(by.MM).toEqual([100, 100, 140, 140])
    expect(by.II).toEqual([200, 200, 310, 260])
  })
  it('feeds smallStateCodes: two squares are small, a big block is not, two islands far apart are one wide box', () => {
    // At 1 px per unit: QQ is 20 x 10 (small), MM 40 x 40 (fine), II 110 x 60 (fine).
    expect(smallStateCodes(stateBoxesFromSquares(grid), 983, 983)).toEqual(['QQ'])
  })
})
