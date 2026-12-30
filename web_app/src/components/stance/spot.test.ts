// #5639: the pinned address. Test-only points and places: nothing here is served.
import { describe, expect, it } from 'vitest'
import { milesApart, milesWords, sitesNear, zoomToSee } from './spot'
import type { MapSite } from './siteMarkers'

const site = (id: string, latitude: number, longitude: number) => ({ id, name: id, status: 'shelter', latitude, longitude, operator: null, sourceName: null, license: null }) as MapSite & { latitude: number; longitude: number }
const at = { lat: 33, lon: -87 }

describe('what is near a pinned address', () => {
  it('measures miles in a straight line', () => {
    expect(milesApart(at, at)).toBe(0)
    expect(milesApart(at, { lat: 34, lon: -87 })).toBeCloseTo(69.1, 1)
    expect(milesApart(at, { lat: 33, lon: -86 })).toBeCloseTo(57.9, 1)
  })
  it('lists the places within 100 miles, nearest first, over a state line too', () => {
    expect(sitesNear([site('far', 36, -87), site('second', 33.5, -87), site('first', 33.01, -87)], at).map((s) => s.site.id)).toEqual(['first', 'second'])
  })
  it('says a distance in whole miles', () => {
    expect([0.2, 0.99, 1.2, 1.6, 40.4].map(milesWords)).toEqual(['less than a mile', 'less than a mile', 'about 1 mile', 'about 2 miles', 'about 40 miles'])
  })
  it('zooms out only as far as it takes to see the nearest place, never past a region or closer than the pin', () => {
    const zooms = [0.1, 2, 20, 90].map((m) => zoomToSee(m, 33))
    expect(zooms).toEqual([...zooms].sort((a, b) => b - a))
    expect(Math.max(...zooms)).toBeLessThanOrEqual(17)
    expect(Math.min(...zooms)).toBeGreaterThanOrEqual(6)
    // The place is inside half of a 320 pixel map at that zoom.
    const milesPerPixel = (z: number) => (156_543 * Math.cos((33 * Math.PI) / 180)) / 2 ** z / 1609.34
    for (const m of [2, 20, 90]) expect(m / milesPerPixel(zoomToSee(m, 33))).toBeLessThan(160)
  })
})
