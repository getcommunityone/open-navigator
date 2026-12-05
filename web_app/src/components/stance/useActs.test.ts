import { describe, expect, it } from 'vitest'
import { actsKey, actsMode, actsRunKey } from './useActs'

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

describe('actsRunKey: the scroller is set up again when the screens change, not only their count (#1759)', () => {
  it('differs when one screen drops out and another comes in, the count staying the same', () => {
    expect(actsRunKey('snap', 3, false, 'overview,voices,sites')).not.toBe(actsRunKey('snap', 3, false, 'overview,voices,money'))
    expect(actsRunKey('pinned', 3, false, 'a,b,c')).not.toBe(actsRunKey('pinned', 3, false, 'a,b,d'))
    expect(actsRunKey('stacked', 3, false, 'a,b,c')).not.toBe(actsRunKey('stacked', 3, false, 'a,c,b'))
  })

  it('does not change when nothing about the screens, count or layout did', () => {
    expect(actsRunKey('snap', 3, false, 'a,b,c')).toBe(actsRunKey('snap', 3, false, 'a,b,c'))
    expect(actsRunKey('snap', 3, undefined, 'a,b,c')).toBe(actsRunKey('snap', 3, true, 'a,b,c'))
  })

  it('still changes with the layout, the count and the end panel', () => {
    const base = actsRunKey('snap', 3, true, 'a')
    expect(actsRunKey('pinned', 3, true, 'a')).not.toBe(base)
    expect(actsRunKey('snap', 4, true, 'a')).not.toBe(base)
    expect(actsRunKey('snap', 3, false, 'a')).not.toBe(base)
  })
})
