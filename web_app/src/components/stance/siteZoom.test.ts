import { describe, expect, it } from 'vitest'
import { clusterSites, pointsBox, scaledUnit, zoomFactor, zoomHelps, zoomSplits, zoomToBox } from './siteMarkers'
import { googleDirectionsUrl, googleSatelliteUrl } from './siteLinks'

const pt = (x: number, y: number) => ({ site: { status: 'operating' }, x, y })

describe('site cluster zoom (#2641)', () => {
  it('pads the members box by 15% each side', () => {
    const v = zoomToBox([0, 0, 100, 50], 2, { minSpan: 1 })
    expect(v[2] - v[0]).toBeCloseTo(130)
    expect(v[3] - v[1]).toBeCloseTo(65)
    expect((v[0] + v[2]) / 2).toBeCloseTo(50)
  })
  it('never zooms closer than the minimum span, and keeps the frame aspect', () => {
    const v = zoomToBox([10, 10, 10.01, 10.01], 1.5, { minSpan: 30 })
    expect(v[2] - v[0]).toBeCloseTo(30)
    expect((v[2] - v[0]) / (v[3] - v[1])).toBeCloseTo(1.5)
  })
  it('measures the zoom and stops when it would not help', () => {
    expect(zoomFactor(100, [0, 0, 25, 10])).toBe(4)
    expect(zoomHelps([0, 0, 100, 50], [0, 0, 95, 50])).toBe(false)
    expect(zoomHelps([0, 0, 100, 50], [0, 0, 40, 20])).toBe(true)
  })
  it('a zoomed cluster splits because the radius shrinks with the zoom', () => {
    const pts = [pt(0, 0), pt(10, 0), pt(100, 0)]
    const unit = 5
    expect(clusterSites(pts, unit * 3).map((c) => c.members.length).sort()).toEqual([1, 2])
    const zoomed = clusterSites(pts, scaledUnit(unit, 4) * 3)
    expect(zoomed.map((c) => c.members.length)).toEqual([1, 1, 1])
    expect(pointsBox(pts)).toEqual([0, 0, 100, 0])
  })
})

describe('site links (#2641)', () => {
  it('builds the satellite and directions links', () => {
    expect(googleSatelliteUrl(33.5, -86.8)).toBe('https://www.google.com/maps/@?api=1&map_action=map&center=33.5,-86.8&zoom=18&basemap=satellite')
    expect(googleDirectionsUrl(33.5, -86.8)).toBe('https://www.google.com/maps/dir/?api=1&destination=33.5,-86.8')
  })
  it('never links a site without coordinates', () => {
    expect(googleSatelliteUrl(null, -86)).toBeNull()
    expect(googleDirectionsUrl(33, undefined)).toBeNull()
    expect(googleDirectionsUrl(NaN, 1)).toBeNull()
  })
})

describe('zoomSplits (#2641)', () => {
  it('splits sites spread wider than the cluster distance will be after the zoom', () => {
    // cluster distance 3 at a 100-wide view; zoom to a 10-wide view makes it 0.3; sites 1 apart split
    expect(zoomSplits([0, 0, 1, 0], [0, 0, 100, 50], [0, 0, 10, 5], 3)).toBe(true)
  })
  it('never splits sites at one spot, so the click opens the list', () => {
    expect(zoomSplits([5, 5, 5, 5], [0, 0, 100, 50], [4, 4, 6.5, 5.25], 3)).toBe(false)
  })
})
