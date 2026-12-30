// #5638: a places map comes closer one step at a time on plain county shapes, and the streets are always the last step.
import { describe, expect, it } from 'vitest'
import { albersLonLat, albersPoint, type Feat } from '../../lib/dotMatrix'
import type { MapSite } from '../stance/siteMarkers'
import { ASPECT, CLOSEST, countyNames, lonLatBox, marksIn, stateFrame, stepToCounty, stepToPoint, stepToSite, stepToSites, type Step } from './placesZoom'

const box = (id: string, x0: number, y0: number, x1: number, y1: number): Feat => ({ id, name: id, polys: [[[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]], bbox: [x0, y0, x1, y1] })
const [cx, cy] = albersPoint(-86.8, 32.8)!
const ALABAMA = box('01', cx - 25, cy - 45, cx + 25, cy + 45)
const WHOLE: Step = { frame: stateFrame(ALABAMA), county: null }
const site = (id: string) => ({ id, name: id }) as MapSite
const group = (count: number) => ({ x: cx, y: cy, lat: 32.8, lon: -86.8, count })

describe('the steps into a state (#5638)', () => {
  it('comes closer on a number while that pulls its places apart, with no streets yet', () => {
    const next = stepToSites([site('a'), site('b')], [cx - 10, cy - 5, cx + 10, cy + 5], WHOLE, 4)
    expect(next.street).toBeUndefined()
    expect(next.frame[2]).toBeLessThan(WHOLE.frame[2])
    expect(next.frame[2] / next.frame[3]).toBeCloseTo(ASPECT)
  })

  it('opens the streets around places too close together to pull apart', () => {
    const next = stepToSites([site('a'), site('b')], [cx, cy, cx, cy], WHOLE, 4)
    expect(next.street).toEqual({ kind: 'sites', fit: [site('a'), site('b')], centre: null })
  })

  it('flies in on one place before its streets open', () => {
    const next = stepToSite(site('a'), [cx, cy], WHOLE)
    expect(next.frame[2]).toBeCloseTo(CLOSEST)
    expect(next.street).toEqual({ kind: 'sites', fit: [site('a')], centre: site('a') })
  })

  it('takes a counted group closer more than once, and always ends on the streets', () => {
    const widths = [WHOLE.frame[2]]
    let at = WHOLE
    while (!at.street && widths.length < 10) {
      at = stepToPoint(group(400), at)
      if (!at.street) widths.push(at.frame[2])
    }
    expect(at.street?.kind).toBe('points')
    expect(widths.length).toBeGreaterThanOrEqual(3)
    expect([...widths].sort((a, b) => b - a)).toEqual(widths)
    expect(stepToPoint(group(1), WHOLE).street).toEqual({ kind: 'points', focus: { lat: 32.8, lon: -86.8, zoom: 17 } })
  })

  it('opens a county, moves between counties, and stays put on the county already open', () => {
    const one = box('01073', cx - 5, cy - 5, cx + 5, cy + 5)
    const next = stepToCounty(one, WHOLE)!
    expect(next.county).toBe(one)
    expect(stepToCounty(one, next)).toBeNull()
    expect(stepToCounty(box('01007', cx + 6, cy - 5, cx + 16, cy + 5), next)?.county?.id).toBe('01007')
  })
})

describe('what a step shows (#5638)', () => {
  it('lists the marks in the frame, or in the county it was opened on', () => {
    const marks = [{ x: cx, y: cy }, { x: cx + 9, y: cy }, { x: cx + 200, y: cy }]
    expect(marksIn(marks, WHOLE)).toHaveLength(2)
    expect(marksIn(marks, { frame: WHOLE.frame, county: box('c', cx - 1, cy - 1, cx + 1, cy + 1) })).toEqual([marks[0]])
  })

  it('names a county only where its name fits and its middle is in view', () => {
    const wide = box('Bibb', cx - 5, cy - 5, cx + 5, cy + 5)
    expect(countyNames([wide], WHOLE.frame, 0.1).map((n) => n.name)).toEqual(['Bibb'])
    expect(countyNames([wide], WHOLE.frame, 1)).toEqual([])
    expect(countyNames([wide], [cx + 100, cy, 10, 6], 0.1)).toEqual([])
  })

  it('asks the server for the part of the state in view, and for all of it across the date line', () => {
    const [lon, lat] = albersLonLat(cx, cy)!
    expect(lon).toBeCloseTo(-86.8)
    expect(lat).toBeCloseTo(32.8)
    const [w, s, e, n] = lonLatBox([cx - 5, cy - 3, 10, 6])!
    expect(w < lon && lon < e && s < lat && lat < n).toBe(true)
    expect(e - w).toBeLessThan(1)
    expect(lonLatBox([-2000, -2000, 6000, 6000])).toBeNull()
  })
})
