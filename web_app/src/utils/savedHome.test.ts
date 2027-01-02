// The reader's home (#6107 follow-up). Test-only places: nothing here is served.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { FoundPlace } from './cornerPicture'
import { nearestWords, rowsOf, GROUPS, type MyBlockItem } from './aroundYou'
import { forgetHome, fromHome, homeOf, milesFrom, readHome, saveHome } from './savedHome'

const place = {
  matched: true, kind: 'address', label: '1 Test St, Testville, ZZ 99999', corner: null, home: [-87, 33], streets: [],
  blocks: [{ geoid: '990010001001001', name: null, side: null, latitude: 33, longitude: -87, outline: [] }],
} as FoundPlace
const home = homeOf(place)!
const stop = (id: string, lat: number) => ({ kind: 'bus_stop', id, name: id, latitude: lat, longitude: -87 }) as unknown as MyBlockItem
const bus = GROUPS.find((g) => g.id === 'bus')!

describe('the home kept in this browser', () => {
  let kept: Map<string, string>
  beforeEach(() => {
    kept = new Map()
    vi.stubGlobal('localStorage', { getItem: (k: string) => kept.get(k) ?? null, setItem: (k: string, v: string) => void kept.set(k, v), removeItem: (k: string) => void kept.delete(k) })
  })
  afterEach(() => vi.unstubAllGlobals())

  it('is each account’s own: signed out, or as someone else, it isn’t there', () => {
    expect(saveHome('7', place)).toBe(true)
    expect(readHome('7')?.label).toBe(place.label)
    expect(readHome(null)).toBeNull()
    expect(readHome('8')).toBeNull()
    forgetHome('7')
    expect(readHome('7')).toBeNull()
    expect(kept.size).toBe(0)
  })

  it('says when the browser keeps nothing, and ignores what it can’t read', () => {
    kept.set('communityone:home:7', '{"label"')
    expect(readHome('7')).toBeNull()
    vi.stubGlobal('localStorage', { getItem: () => { throw new Error('no') }, setItem: () => { throw new Error('no') } })
    expect(saveHome('7', place)).toBe(false)
    expect(readHome('7')).toBeNull()
  })
})

describe('how far from home', () => {
  it('is a straight line, and to a path it is to its nearest part', () => {
    expect(milesFrom(home, { lat: 34, lon: -87 })).toBeCloseTo(69.09, 1)
    expect(milesFrom(home, { lat: 33.5, lon: -87, lines: [[[33.01, -87.1], [33.01, -86.9]]] })).toBeCloseTo(0.69, 1)
    expect([fromHome(0.04), fromHome(0.42), fromHome(1.02)]).toEqual(['less than a tenth of a mile from your home', '0.4 miles from your home', '1.0 mile from your home'])
  })

  it('lists the nearest first, and claims a nearest only when every place on record was sent', () => {
    const items = [stop('Far', 33.1), stop('Near', 33.01)]
    expect(rowsOf(items, bus, true, home).map((r) => r.name)).toEqual(['Near', 'Far'])
    expect(rowsOf(items, bus, true, home)[0]!.detail).toBe('0.7 miles from your home')
    expect(rowsOf(items, bus).map((r) => r.detail)).toEqual([null, null])
    expect(nearestWords(items, 2, home)).toBe('The nearest one on the map is 0.7 miles from your home, in a straight line.')
    expect(nearestWords(items.slice(0, 1), 1, home)).toBe('It is 6.9 miles from your home, in a straight line.')
    expect(nearestWords(items, 900, home)).toBeNull()
    expect(nearestWords(items, 2, null)).toBeNull()
  })
})
