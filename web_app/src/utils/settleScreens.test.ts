import { describe, expect, it } from 'vitest'
import { SETTLE_START, settleScreens, settledIds } from './settleScreens'

const all = ['a', 'b', 'c', 'd']
describe('settleScreens (#1757)', () => {
  it('holds the full list while requests are out', () => {
    const s = settleScreens(SETTLE_START, { keptIds: ['a', 'c'], ready: false, timedOut: false })
    expect(s).toBe(SETTLE_START)
    expect(settledIds(s, all)).toEqual(all)
  })
  it('drops the empty screens in one step when everything has answered', () => {
    const s = settleScreens(SETTLE_START, { keptIds: ['a', 'c'], ready: true, timedOut: false })
    expect(settledIds(s, all)).toEqual(['a', 'c'])
  })
  it('commits at the limit, then allows one more step', () => {
    const t = settleScreens(SETTLE_START, { keptIds: ['a', 'b', 'c'], ready: false, timedOut: true })
    expect(settledIds(t, all)).toEqual(['a', 'b', 'c'])
    expect(settleScreens(t, { keptIds: ['a', 'b'], ready: false, timedOut: true })).toBe(t)
    const f = settleScreens(t, { keptIds: ['a', 'c'], ready: true, timedOut: true })
    expect(settledIds(f, all)).toEqual(['a', 'c'])
  })
  it('never changes once final', () => {
    const f = settleScreens(SETTLE_START, { keptIds: ['a'], ready: true, timedOut: false })
    expect(settleScreens(f, { keptIds: ['a', 'b'], ready: true, timedOut: true })).toBe(f)
  })
})
