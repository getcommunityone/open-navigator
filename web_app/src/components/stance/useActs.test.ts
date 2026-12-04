import { describe, expect, it } from 'vitest'
import { actsKey, actsMode } from './useActs'

describe('actsKey: when a story rebuilds its list of screens (#1731)', () => {
  it('rebuilds the list in the pinned layout whenever the set of screens changes', () => {
    expect(actsKey('pinned', 'overview,voices,sites')).toBe('overview,voices,sites')
    expect(actsKey('pinned', 'overview,sites')).not.toBe(actsKey('pinned', 'overview,voices,sites'))
  })

  it('keeps one list on a phone and with reduced motion, whatever screens drop out', () => {
    expect(actsKey('snap', 'overview,sites')).toBe(actsKey('snap', 'overview,voices,sites'))
    expect(actsKey('stacked', 'overview,sites')).toBe(actsKey('stacked', 'overview,voices,sites'))
  })

  it('starts a new list when the layout itself changes (a phone turned sideways past the wide breakpoint)', () => {
    const screens = 'overview,voices,sites'
    expect(actsKey(actsMode(false, false), screens)).not.toBe(actsKey(actsMode(false, true), screens))
  })
})
